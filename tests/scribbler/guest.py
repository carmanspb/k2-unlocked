"""Boot one assembled K2 candidate on a temporary T113."""
import importlib.util
import json
import os
import pty
import re
import shutil
import struct
import subprocess
import sys
import time
import tty
from contextlib import ExitStack
from pathlib import Path

import profiles
import smoke
import box
import controls
import bus_faults
import controller_evidence
import mcu_wire
import wall_budget
import measured_mesh
from guest_runtime import selected_native_pair
from ramroot import MAX_RAM_WORKSPACE, compress_initramfs

FORK = Path('fork').resolve()
sys.path[:0] = [str(FORK / 'tools' / name) for name in ['k2-kernel', 'k2-plus', 'k2-klipper']]
import check
import profile
import run


def initramfs(model, case, scenario, units, fault=None, genuine=False, calibration=None):
    if scenario in ('smoke', 'adaptive-diagnostic', 'refill-source'):
        if genuine:
            if calibration:
                Path('root/saved-mesh.cfg').write_text(calibration)
                Path('root/adaptive-mesh').touch()
            elif fault not in ('standby-daemon-crash', 'standby-daemon-hang', 'startup-owner-loss'):
                raise ValueError('Genuine print case requires an exact measured calibration profile')
        else:
            Path('root/saved-mesh.cfg').write_text(smoke.profile(model))
    Path('root/model').write_text(model)
    Path('root/case').write_text(case)
    Path('root/scenario').write_text(scenario)
    Path('root/units').write_text(str(units))
    if fault:
        Path('root/fault-case').write_text(fault)
    if genuine:
        Path('root/genuine-controller').touch()
    paths = [str(p.relative_to('root')) for p in Path('root').rglob('*')
             if not any(part in ('scipy', 'moonraker', 'gstreamer-1.0') for part in p.parts)]
    with open('init.cpio', 'wb') as dest:
        subprocess.run(['cpio', '-o', '-H', 'newc', '--owner=0:0'], cwd='root',
                       input=('\n'.join(paths) + '\n').encode(), stdout=dest, check=True)
    compress_initramfs(Path('init.cpio'), Path('init.cpio.gz'))


def guest(model, panel, case):
    Path('args').write_bytes(check.handoff(panel))
    start = 0x50000000
    size = Path('init.cpio.gz').stat().st_size
    run.require(size < MAX_RAM_WORKSPACE, 'RAM workspace too large')
    for name, value in [('start', start), ('end', start + size)]:
        subprocess.run(['fdtput', '-t', 'x', 'args', '/chosen', 'linux,initrd-' + name,
                        hex(value)], check=True)
    machine = 'creality-t113,screen=480x800,wifi=none,backlight=5:PF0:low,rs485-uart=5,rs485-boards=boards'
    machine += ',panel=rgb' if model == 'K2Plus' else ',panel=dsi,panel-id=540501'
    command = ['./qemu', '-M', machine, '-nodefaults', '-display', 'none', '-nic', 'none',
               '-no-reboot', '-serial', 'stdio', '-serial', 'null',
               '-serial', 'unix:uart0', '-serial', 'unix:uart1']
    for path, addr in [('z', '0x44000000'), ('args', '0x40000100'),
                       ('init.cpio.gz', hex(start)), ('stub', '0x4b000000,cpu-num=0')]:
        command += ['-device', f'loader,file={path},addr={addr},force-raw=on']
    return command


def boards(model, case, firmware, genuine=False):
    inputs = FORK / 'host/core/src'
    if model == 'K2Plus':
        printer = profile.printer_profile()
        drives = (inputs / 'rs485-k2-belts.txt').read_text()
        for addr in ('83', '84'):
            drives += '\n' + '\n'.join(line.replace(' 81', ' ' + addr, 1)
                                        for line in drives.splitlines()
                                        if line.startswith(('drive 81', 'param 81 '))) + '\n'
    else:
        printer = json.loads((inputs / 'testdata/templates/creality-k2-pro.printer.json').read_text())
        drives = (inputs / 'rs485-k2.txt').read_text()
    for chip, name in zip(printer['mcus'], firmware, strict=True):
        chip['firmware'] = name
        if '_G50-' in name:
            chip['family'] = 'gd32f502'
    if case == 'cfs':
        printer['box'] = {'filament': 0, 'cut_switch': '1:PB9'}
    if case in ('zero', 'small'):
        drives = offset(drives, 0 if case == 'zero' else .15)
        head = printer['mcus'][1]
        head['behind'] = offset(head['behind'], .06)
    if genuine:
        drives = ''  # Explicit empty description disables built-in responders.
        printer['mcus'][1].pop('behind', None)
    Path('boards').write_text(drives)
    Path('printer.json').write_text(json.dumps(printer))


def chips(stack, firmware, host, capture_mcu=False, controllers=None):
    procs = {}
    for i, name in enumerate(firmware):
        machine = f'printer-boards,desc=printer.json,world=world,chip={i},line-rate=on'
        cmd = ['./qemu', '-nodefaults', '-display', 'none', '-icount', 'shift=3,sleep=on,align=on',
               '-M', machine, '-kernel', 'firmware/' + name,
               '-serial', 'pty' if host else f'unix:uart{i},server=on,wait=off']
        if i == 0:
            cmd += ['-qmp', 'unix:qmp,server=on,wait=off']
        if controllers and i == 0:
            controllers.connect_main_chip(cmd)
        if controllers and i == 1:
            controllers.connect_extruder(stack, run.start, cmd)
        if capture_mcu:
            mcu_wire.capture_serial(cmd, i, server=True)
        key = f'chip{i}'
        with open('commands.log', 'a') as stream:
            print(*cmd, file=stream)
        procs[key] = run.start(stack, key, cmd)
        for _ in range(100):
            time.sleep(.05)
            if (Path(f"uart{i}").exists() or (host and port(i))):
                break
            run.require(procs[key].poll() is None, 'See ' + key)
        else:
            raise TimeoutError("No MCU serial port")
    return procs


def port(i):
    match = re.search(r'/dev/pts/\d+', Path(f'chip{i}.log').read_text(errors='replace'))
    return match[0] if match else None


def offset(description, value):
    def replace(match):
        return match[1] + struct.pack('<f', value).hex()
    changed, count = re.subn(r'(?m)^(param 8[1-4] 19 )\w+$', replace, description)
    run.require(count == (4 if 'drive 84' in description else 1), 'Incomplete motor fixture')
    return changed


def host_control(stack, procs, model, case):
    # Keep the packaged Python source. Klipper rebuilds its native extension on x86.
    shutil.copytree('root/usr/lib/k2-unlocked/klipper', 'host', ignore=shutil.ignore_patterns('*.so'))
    shutil.copytree('root/etc/k2-unlocked/defaults/klipper', 'config')
    shutil.copy(f'config/{model}.cfg', 'config/printer.cfg')
    master, slave = pty.openpty()
    for fd in (master, slave):
        stack.callback(os.close, fd)
    tty.setraw(slave)
    ports = (port(0), port(1), os.ttyname(slave))
    for cfg in (Path('config/printer.cfg'), Path('config/cfs.cfg')):
        text = cfg.read_text().replace('/mnt/UDISK/.k2-unlocked/printer_data', str(Path.cwd()))
        for number, path in zip((2, 3, 5), ports):
            text = text.replace(f'/dev/ttyS{number}', path)
        cfg.write_text(text)
    for name in ('gcodes', 'state'):
        Path(name).mkdir()
    if case == 'cfs':
        with open('boards', 'a') as stream:
            stream.write('\n' + run.BOX)
        procs['link'] = run.start(stack, 'link', [sys.executable, FORK / 'tools/k2-klipper/link.py'])
    binary = './bus' if case == 'cfs' else './solo'
    procs['bus'] = run.start(stack, 'bus', [binary, str(master)], pass_fds=(master,),
                             stdin=stack.enter_context(open('boards')))
    procs['klipper'] = run.start(stack, 'klipper', [sys.executable, 'host/klippy/klippy.py',
                                                   'config/printer.cfg', '-I', 'input', '-a', 'api',
                                                   '-l', 'klippy.log'])
    return [sys.executable, '-u', 'root/tools/probe/exercise.py', model, case]


def wait_for_job(procs, row, fault_driver=None):
    host, case = row['engine'] == 'host', row['case']
    seconds = wall_budget.seconds(row)
    print(f'K2 harness host wall budget {seconds}s', flush=True)
    deadline = time.monotonic() + seconds
    previous = None
    actions = controls.Actions(row)
    while time.monotonic() < deadline:
        if any(key.startswith('box') for key in procs):
            for _ in range(10):
                previous = box.observe(previous)
                time.sleep(.1)
        else:
            time.sleep(1)
        serial = Path('serial.log').read_text(errors='replace')
        actions.observe(serial)
        if fault_driver and fault_driver.error:
            raise RuntimeError('Fault actor failed: ' + fault_driver.error)
        run.require('Kernel panic' not in serial, 'Guest kernel panic')
        if host and procs['serial'].poll() is not None:
            run.require(procs['serial'].returncode == 0, 'Host exercise failed')
            if case == 'cfs':
                signals = [s.split()[0] for s in Path('link.log').read_text().splitlines()]
                run.require(signals == ['0', '1', '0', '2', '0', '1', '0', '2'], 'Unexpected CFS link transitions')
            actions.assert_complete()
            return
        for key, proc in procs.items():
            run.require(proc.poll() is None, f'Unexpected {key} exit')
        if not host and 'K2 EXIT ' in serial:
            run.require('K2 EXIT 0' in serial, 'Guest exercise failed')
            actions.assert_complete()
            if fault_driver:
                fault_driver.close()
                fault_driver.verify(serial)
            return
    raise TimeoutError('No completion marker before timeout')


def start_fault_guest(stack, command, driver=None):
    # QEMU RS-485 debug writes stderr, while the guest console writes stdout.
    # Keep the two original byte streams distinct so neither can break JSON
    # receipts or persistent daemon records in the other.
    console = stack.enter_context(open('serial.log', 'wb'))
    wire = stack.enter_context(open('wire.log', 'wb'))
    stdin = (subprocess.PIPE if driver and driver.case in ('standby-mdly', 'active-motor-late', 'startup-owner-loss')
             else subprocess.DEVNULL)
    proc = subprocess.Popen(command, stdout=console, stderr=wire, stdin=stdin)
    if driver:
        driver.console_input = proc.stdin
    stack.callback(run.stop, proc)
    return proc


def attach_fault_driver(stack, cmd, firmware, driver, controllers=None):
    if driver.capture_mcu:
        for index in range(len(firmware)):
            mcu_wire.capture_serial(cmd, index, server=False)
    driver.attach(stack, cmd, controllers)


def controller_helper(row):
    if not row.get('genuine'):
        return None
    helper = FORK / 'tools/k2-wch/stock_controllers.py'
    if not helper.is_file() or not os.access('qemu-rv32', os.X_OK):
        raise RuntimeError('Genuine controller emulator unavailable; no model fallback')
    spec = importlib.util.spec_from_file_location('stock_controllers', helper)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(helper.parent))
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def start_guest_components(stack, row, firmware, driver, helper):
    host = row['engine'] == 'host'
    model, case = row['model'], row['case']
    controllers = None
    if not host:
        cmd = guest(model, profiles.PANELS[model], case)
        if helper:
            images = profiles.controller_images(row)
            extra = ({'extruder_motor_image': images['EXTRUDER']}
                     if 'EXTRUDER' in images else {})
            controllers = helper.connect(stack, run.start, model=model, case=case,
                                         qemu_rv32=Path('qemu-rv32').resolve(),
                                         motor_image=images['MOTOR'], belt_image=images.get('BELT'),
                                         rfid_image=images['RFID'], command=cmd, motion=True,
                                         shared_clock=True, timed_step=True, timed_wire=True, **extra)
    try:
        procs = chips(stack, firmware, host, bool(driver and driver.capture_mcu), controllers)
        if controllers:
            controllers.arm_timed_step()
    except Exception:
        if controllers:
            record_controller_receipt(controllers)
        raise
    if controllers:
        procs.update(controllers.procs)
    if host:
        return procs, host_control(stack, procs, model, case) + [profiles.scenario(row)], None
    if row['box']:
        procs.update(box.connect(stack, run.start, row['box'], cmd, profiles.unit_count(row),
                                 fault_control=bool((driver and driver.kind == 'jam') or row.get('refill')
                                                    or row.get('multicfs') == 'startup-link-reclaim'),
                                 refill=bool(row.get('refill'))))
    if driver:
        attach_fault_driver(stack, cmd, firmware, driver, controllers)
    return procs, cmd, controllers


def record_controller_receipt(controllers):
    receipt = controllers.receipt()
    # QMP CPU/DMA/RAM snapshots are useful locally, but the hosted
    # artifact must not expose raw stock controller memory.
    diagnostics = {f"{entry['bus']}:{entry['role']}:{entry['address']}": entry.pop('debug_state')
                   for entry in receipt.get('endpoints', []) if 'debug_state' in entry}
    if diagnostics:
        Path('stock-controller-diagnostics.json').write_text(json.dumps(diagnostics))
    Path(controller_evidence.RECEIPT).write_text(json.dumps(receipt))


def guest_calibration(row, helper):
    calibration = None
    if helper and (row.get('refill') or row.get('adaptive_diagnostic') or (row.get('fault') and row['fault'] not in ('standby-daemon-crash', 'standby-daemon-hang', 'startup-owner-loss'))):
        receipt_path = os.environ.get('SCRIBBLER_MEASURED_MESH_RECEIPT')
        if not receipt_path:
            raise ValueError('Missing genuine fault calibration receipt')
        receipt_path = Path(receipt_path)
        receipt = json.loads(receipt_path.read_text())
        selected = measured_mesh.workspace_inputs(row, profiles.unit_count(row))
        if receipt.get('observer_equivalence'):
            if not row.get('adaptive_diagnostic') or os.environ.get('SCRIBBLER_STOCK_TRACKING_OBSERVER') != '81':
                raise ValueError('Observer-derived calibration is restricted to the local observed diagnostic')
            measured_mesh.verify_observer_lineage(receipt, selected, receipt_path,
                os.environ.get('SCRIBBLER_MEASURED_MESH_OBSERVER_AUDIT_SHA'))
        calibration = measured_mesh.verified_profile(receipt, selected, (receipt_path.parent/'serial.log').read_bytes())
    return calibration


def launch(row):
    wall_budget.seconds(row)
    if row.get('refill'):
        import refill_case
        refill_case.require_plant_source(FORK)
    host = row['engine'] == 'host'
    model, case = row['model'], row['case']
    helper = controller_helper(row)
    native = selected_native_pair(Path('root'), Path('upper/lib/apk/db/installed'))
    if (row.get('fault') or helper) and not native:
        raise ValueError('Nightly genuine and fault cases require the selected native Hardware Bus pair')
    if native and host:
        raise ValueError('Packaged ARM Hardware Bus requires the ARM guest')
    firmware = profiles.images(row)
    run.require(not Path('world').exists(), 'Use a fresh working directory')
    manifest = json.loads(Path('manifest.json').read_text())
    run.require({'K2Plus': 'k2-plus', 'K2Pro': 'k2-pro'}[model] in manifest['models'],
                'Selected firmware excludes this printer')
    boards(model, case, firmware, genuine=bool(helper))
    os.environ.update(SCRIBBLER_BUSY_SLOW='1', SCRIBBLER_PROBE_SLOW='1', SCRIBBLER_SLOW='1',
                      SCRIBBLER_LAG_SLOW='1' if host else '20')
    if host:
        os.environ.pop('SCRIBBLER_CLOCK_FILE', None)
    else:
        calibration = guest_calibration(row, helper)
        initramfs(model, case, profiles.scenario(row), profiles.unit_count(row), row.get('fault'),
                  genuine=bool(helper), calibration=calibration)
        Path('z').write_bytes(check.payload(Path('boot.img').read_bytes()))
        os.environ['SCRIBBLER_CLOCK_FILE'] = str(Path('clock').resolve())
    fault_driver = bus_faults.Driver(row) if row.get('fault') else None
    if row.get('refill') or (fault_driver and fault_driver.kind not in ('crash', 'hang', 'restart')):
        os.environ['SCRIBBLER_RS485_DEBUG'] = '1'
    with ExitStack() as stack:
        procs, cmd, controllers = start_guest_components(stack, row, firmware, fault_driver, helper)
        with open('commands.log', 'a') as stream:
            print(*cmd, file=stream)
        procs['serial'] = (start_fault_guest(stack, cmd, fault_driver) if fault_driver or row.get('refill') else
                           run.start(stack, 'serial', cmd, stdin=subprocess.DEVNULL))
        try:
            wait_for_job(procs, row, fault_driver)
        finally:
            if controllers:
                record_controller_receipt(controllers)


if __name__ == '__main__':
    launch(json.loads(os.environ['ROW']))
