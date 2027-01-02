"""Launch the packaged Hardware Bus and Klipper in the disposable ARM guest."""
import grp
import os
import pwd
import select
import shlex
import stat
import subprocess
import sys
from pathlib import Path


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


def run(args):
    if not native_pair(Path('/')):
        raise ValueError('Expected packaged Hardware Bus')
    identity = guest_identity()
    bus_command = service_command()
    old_priority = os.getpriority(os.PRIO_PROCESS, 0)
    read_fd, write_fd = os.pipe()
    daemon = klippy = exercise = None
    try:
        try:
            bus_command[bus_command.index('--ready-fd') + 1] = str(write_fd)
            # Both production services run at nice -5. Set it before
            # dropping privileges, and restore the exercise's own priority.
            try:
                os.setpriority(os.PRIO_PROCESS, 0, -5)
                daemon = subprocess.Popen(bus_command, pass_fds=(write_fd,),
                                          umask=0o077, **identity)
            finally:
                os.close(write_fd)
            await_ready(read_fd, daemon)
            print('K2 STEP hardware bus ready', flush=True)
            klippy = subprocess.Popen(
                [sys.executable, '/usr/lib/k2-unlocked/klipper/klippy/klippy.py',
                 'config/printer.cfg', '-I', 'input', '-a', 'api', '-l', 'klippy.log'],
                umask=0o007, **identity)
        finally:
            os.close(read_fd)
            os.setpriority(os.PRIO_PROCESS, 0, old_priority)
        exercise = subprocess.Popen(
            [sys.executable, '-u', '/tools/probe/exercise.py', *args])
        pid, status = os.waitpid(-1, 0)
        processes = {process.pid: process for process in (daemon, klippy, exercise)}
        finished = processes[pid]
        finished.returncode = os.waitstatus_to_exitcode(status)
        if finished is not exercise:
            raise RuntimeError('Hardware Bus or Klipper exited during exercise')
        if daemon.poll() is not None or klippy.poll() is not None:
            raise RuntimeError('Hardware Bus or Klipper exited before completion')
        return exercise.returncode
    finally:
        for process in (exercise, klippy, daemon):
            stop(process)
        print('K2 BUS LOG', flush=True)
        if LOG.is_file():
            print(LOG.read_text(errors='replace'), flush=True)


if __name__ == '__main__':
    sys.exit(run(sys.argv[1:]))
