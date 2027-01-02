"""Launch the packaged Hardware Bus and Klipper in the disposable ARM guest."""
import grp
import json
import os
import pwd
import re
import signal
import socket
import time
import select
import shlex
import stat
import subprocess
import sys
from pathlib import Path

import bus_faults


CLIENT = 'usr/lib/k2-unlocked/klipper/klippy/extras/k2_hardware_bus_client.py'
BUS = 'usr/sbin/k2-hardware-bus'
SERVICE = 'etc/init.d/k2-hardware-bus'
POLICIES = ('etc/k2-unlocked/hardware-bus/recovery-v1.conf',
            'etc/k2-unlocked/hardware-bus/readiness-v1.conf')
RUNTIME = Path('/run/k2-hardware-bus')
LOG = Path('/mnt/UDISK/.k2-unlocked/printer_data/logs/hardware-bus/k2-hardware-bus.log')


def native_pair(root):
    paths = [root / name for name in (CLIENT, BUS, SERVICE, *POLICIES)]
    present = [path.is_file() for path in paths]
    if not any(present):
        return False
    if not all(present):
        missing = [str(path.relative_to(root)) for path, exists in zip(paths, present)
                   if not exists]
        raise ValueError('Incomplete packaged Hardware Bus: ' + ', '.join(missing))
    if not (root / BUS).stat().st_mode & stat.S_IXUSR:
        raise ValueError('Packaged Hardware Bus is not executable')
    return True


def selected_native_pair(root, database):
    packages = {'P:k2-unlocked-hardware-bus', 'P:k2-hardware-bus'}
    installed = packages.intersection(database.read_text().splitlines())
    if installed and installed != packages:
        raise ValueError('Incomplete selected Hardware Bus package pair')
    native = native_pair(root)
    if native != bool(installed):
        raise ValueError('Staged Hardware Bus does not match selected packages')
    return native


def directory(path, uid, gid, mode):
    path.mkdir(parents=True, exist_ok=True)
    os.chown(path, uid, gid)
    path.chmod(mode)


def guest_identity():
    account = pwd.getpwnam('klipper')
    uid, gid = account.pw_uid, account.pw_gid
    groups = os.getgrouplist(account.pw_name, gid)
    rule = ['ttyS[0-9]+', 'root:dialout', '0660']
    if not any(line.split() == rule for line in Path('/etc/mdev.conf').read_text().splitlines()):
        raise ValueError('Unexpected packaged serial device permissions')
    dialout = grp.getgrnam('dialout').gr_gid
    if dialout not in groups:
        raise ValueError('Packaged Klipper account lacks serial access')
    for number in (2, 3, 5):
        path = Path(f'/dev/ttyS{number}')
        if not stat.S_ISCHR(path.stat().st_mode):
            raise ValueError(f'Not a guest UART: {path}')
        # The temporary guest bypasses mdev; apply the packaged ttyS rule.
        os.chown(path, 0, dialout)
        path.chmod(0o660)

    # The direct exercise has a private working directory rather than the
    # full firmware's Moonraker and persistent-storage setup.
    data = Path.cwd()
    for path in (data, data / 'config', data / 'state', data / 'gcodes'):
        directory(path, uid, gid, 0o750)
    for path in (data / 'config').iterdir():
        os.chown(path, uid, gid)
    directory(data / 'logs', 0, grp.getgrnam('k2-config').gr_gid, 0o2770)
    directory(LOG.parent, uid, gid, 0o750)
    directory(RUNTIME, uid, gid, 0o700)
    Path('/tmp').chmod(0o1777)
    return dict(user=uid, group=gid, extra_groups=groups)


def service_command():
    # Reuse the selected package's OpenRC declarations, not a second
    # implementation of its daemon arguments or a lab-only transport.
    script = ('. "$1"; printf "%s\\n" "$command" "$command_args" '
              '"$command_user" "$notify" "$start_stop_daemon_args"')
    lines = subprocess.check_output(
        ['/bin/sh', '-c', script, 'service', '/' + SERVICE], text=True
    ).splitlines()
    command, arguments, user, notify, priority = lines
    expected = ('/' + BUS, 'klipper:klipper', 'fd:3', '--nicelevel -5')
    if (command, user, notify, priority) != expected:
        raise ValueError('Unexpected packaged Hardware Bus service contract')
    args = shlex.split(arguments)
    if args[args.index('--ready-fd') + 1] != '3':
        raise ValueError('Expected OpenRC readiness descriptor')
    return [command, *args]


def await_ready(fd, daemon, timeout=30):
    ready, _, _ = select.select([fd], [], [], timeout)
    if not ready or os.read(fd, 1) != b'\n' or daemon.poll() is not None:
        raise RuntimeError('Hardware Bus did not report readiness')
    if not (RUNTIME / 'control.sock').is_socket():
        raise RuntimeError('Hardware Bus control socket missing')


def stop(process):
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)


def launch_pair(identity, fault=None):
    bus_command = service_command()
    old_priority = os.getpriority(os.PRIO_PROCESS, 0)
    read_fd, write_fd = os.pipe()
    daemon = klippy = None
    try:
        try:
            bus_command[bus_command.index('--ready-fd') + 1] = str(write_fd)
            os.setpriority(os.PRIO_PROCESS, 0, -5)
            daemon = subprocess.Popen(bus_command, pass_fds=(write_fd,),
                                      umask=0o077, **identity)
        finally:
            os.close(write_fd)
        await_ready(read_fd, daemon)
        print('K2 STEP hardware bus ready', flush=True)
        if fault and bus_faults.CASES[fault][1] == 'startup':
            print(bus_faults.MARKER + fault, flush=True)
        klippy = subprocess.Popen(
            [sys.executable, '/usr/lib/k2-unlocked/klipper/klippy/klippy.py',
             'config/printer.cfg', '-I', 'input', '-a', 'api', '-l', 'klippy.log'],
            umask=0o007, **identity)
        return daemon, klippy
    except BaseException:
        stop(klippy)
        stop(daemon)
        raise
    finally:
        os.close(read_fd)
        os.setpriority(os.PRIO_PROCESS, 0, old_priority)


def expected_daemon_loss(kind, daemon):
    if kind in ('crash', 'hang'):
        return True
    if kind not in ('storm', 'gpio', *bus_faults.MOTOR_FAULTS) or not LOG.is_file():
        return False
    log = LOG.read_text(errors='replace')
    if kind in bus_faults.MOTOR_FAULTS:
        proof = bus_faults.motor_terminal(log, 0x84, kind, require_owner_loss=True)
    else:
        parser = bus_faults.storm_fault if kind == 'storm' else bus_faults.gpio_fault
        proof = parser(log, require_owner_loss=True)
    if not proof:
        return False
    print('K2 FAULT NATIVE TERMINAL ' + json.dumps(dict(proof, kind=kind,
                                                            daemon_exit=daemon.returncode)), flush=True)
    return True


def watch_exercise(daemon, klippy, exercise, kind):
    processes = {process.pid: process for process in (daemon, klippy, exercise)}
    daemon_loss_verified = False
    while True:
        pid, status = os.waitpid(-1, 0)
        finished = processes[pid]
        finished.returncode = os.waitstatus_to_exitcode(status)
        if finished is exercise:
            break
        if finished is daemon and expected_daemon_loss(kind, daemon):
            daemon_loss_verified = True
            continue
        raise RuntimeError('Hardware Bus or Klipper exited during exercise')
    if (daemon.poll() is not None and not daemon_loss_verified
            and not expected_daemon_loss(kind, daemon)) or klippy.poll() is not None:
        raise RuntimeError('Hardware Bus or Klipper exited before completion')
    return exercise.returncode


def startup_owner_status(rpc, require):
    status = rpc('objects/query', objects={
        'motor_control': None, 'box': None, 'serial_485 serial485': None,
        'virtual_sdcard': None})['status']
    bus = status['serial_485 serial485']
    before = dict(motor_ready=status['motor_control']['motor_ready'],
                  startup=status['box'].get('startup_phase'),
                  printing=status['virtual_sdcard']['is_active'],
                  connected=bus['connected'], generation=bus['client_generation'])
    require(before['motor_ready'] is False and before['startup'] == 'discovering'
            and before['printing'] is False and before['connected'] is True
            and before['generation'] > 0, 'Not a connected pre-ready startup owner')
    return before


def verify_owner_socket_closed():
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as endpoint:
        endpoint.settimeout(1)
        try:
            endpoint.connect(str(RUNTIME / 'control.sock'))
        except (ConnectionRefusedError, FileNotFoundError):
            pass
        else:
            raise RuntimeError('Stale owner left accepting native socket')


def startup_owner_loss(daemon, klippy, fault):
    """Kill only the real principal after host confirms its held A2 lease."""
    from run import rpc, require
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        require(daemon.poll() is None and klippy.poll() is None,
                'Unexpected process loss before verified startup stimulus')
        if not select.select([sys.stdin], [], [], .02)[0]:
            continue
        line = sys.stdin.readline().strip()
        token = line.removeprefix(bus_faults.OWNER_LOSS_ACK)
        require(line.startswith(bus_faults.OWNER_LOSS_ACK)
                and re.fullmatch('[0-9a-f]{64}', token), 'Invalid startup receiver ACK')
        before = startup_owner_status(rpc, require)
        require(daemon.poll() is None and klippy.poll() is None,
                'Owner or daemon was already lost')
        require(b'klippy.py' in (Path('/proc') / str(klippy.pid) / 'cmdline').read_bytes(),
                'Unexpected owner PID')
        print('K2 FAULT STARTUP BEFORE ' + json.dumps(before, sort_keys=True), flush=True)
        started = time.monotonic()
        klippy.kill()
        owner_exit = klippy.wait(timeout=5)
        daemon_exit = daemon.wait(timeout=5)
        require(owner_exit == -signal.SIGKILL and daemon_exit > 0,
                'Unquiesced owner loss did not independently terminate native daemon')
        verify_owner_socket_closed()
        terminal = bus_faults.startup_owner_terminal(LOG.read_text(errors='replace'))
        require(bool(terminal), 'Native terminal reason is not loss of original A2 owner')
        result = dict(case=fault, outcome='owner-revoked', before=before,
                      owner_pid=klippy.pid, owner_exit=owner_exit,
                      daemon_exit=daemon_exit, socket_closed=True, token=token,
                      terminal=terminal, elapsed_s=time.monotonic()-started)
        print('K2 FAULT RESULT ' + json.dumps(result, sort_keys=True), flush=True)
        return 0
    raise TimeoutError('No host-verified held startup A2 response')


def run(args):
    if not native_pair(Path('/')):
        raise ValueError('Expected packaged Hardware Bus')
    identity = guest_identity()
    fault_path = Path('/fault-case')
    fault = fault_path.read_text().strip() if fault_path.is_file() else None
    kind = bus_faults.CASES[fault][0] if fault else None
    daemon = klippy = exercise = None
    try:
        daemon, klippy = launch_pair(identity, fault)
        if kind == 'owner-loss':
            return startup_owner_loss(daemon, klippy, fault)
        command = [sys.executable, '-u', '/tools/probe/exercise.py', *args]
        if fault:
            command[2] = '/tools/probe/fault_exercise.py'
            command += [fault, str(daemon.pid)]
        exercise = subprocess.Popen(command)
        result = watch_exercise(daemon, klippy, exercise, kind)
        if result == 0 and kind == 'restart':
            # Explicit paired service stop/start at verified standby. Keep
            # the existing daemon lock and journal, never clear quarantine.
            stop(klippy)
            stop(daemon)
            print('K2 STEP explicit paired service restart', flush=True)
            daemon, klippy = launch_pair(identity)
            command[-1] = str(daemon.pid)
            exercise = subprocess.Popen(command + ['after-restart'])
            result = watch_exercise(daemon, klippy, exercise, None)
        return result
    finally:
        for process in (exercise, klippy, daemon):
            stop(process)
        print('K2 BUS LOG', flush=True)
        if LOG.is_file():
            print(LOG.read_text(errors='replace'), flush=True)


if __name__ == '__main__':
    sys.exit(run(sys.argv[1:]))
