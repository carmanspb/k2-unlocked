"""Virtual SD lifecycle shared by the host control and the ARM guest."""
import math
import sys
import time
from pathlib import Path

from run import command, require, rpc, sample


def startup(case):
    for _ in range(240):
        time.sleep(.5)
        if not Path('api').exists():
            continue
        info = rpc('info')
        if info['state'] == 'startup':
            continue
        require(info['state'] == 'ready', info['state_message'])
        state = sample({})
        if case == 'zero':
            require(not state['motor_control']['motor_ready'], 'Zero calibration accepted')
            log = Path('klippy.log').read_text(errors='replace')
            if ('param_elec_offset_err_deg calibration value is near-zero (0.000000)' in log
                    and 'Motor calibration could not be verified' in log):
                print('K2 STEP rejected zero')
                return
        elif state['motor_control']['motor_ready']:
            require(not state['toolhead']['homed_axes'], 'Expected cold startup')
            if case != 'cfs' or state['box']['data_ready']:
                print('K2 STEP motors ready')
                return
    raise TimeoutError('MCU, motor or CFS startup incomplete')


def wait_pause(cfs):
    loaded = []
    heated = set()
    printing = False
    deadline = time.monotonic() + 1800
    while time.monotonic() < deadline:
        state = sample({})
        phase = state['print_stats']['state']
        printing |= phase == 'printing'
        if cfs:
            slot = state['box']['loaded_slot']
            if slot in (0, 1) and slot not in loaded:
                loaded.append(slot)
                print('K2 STEP loaded', slot)
        for name, target in [('extruder', 210), ('heater_bed', 50)]:
            heater = state[name]
            if heater['target'] >= target and heater['temperature'] >= target - 3:
                heated.add(name)
        if phase == 'paused':
            require(printing and state['pause_resume']['is_paused'], 'Missing print or pause')
            require(state['toolhead']['homed_axes'] == 'xyz', 'Missing XYZ homing')
            require('extruder' in heated, 'Missing nozzle heating')
            if cfs:
                require('heater_bed' in heated and loaded == [0, 1], 'Missing heat or change')
                mesh = state['bed_mesh']['probed_matrix']
                require(len(mesh) == 11 and all(len(row) == 11 and all(map(math.isfinite, row))
                                                for row in mesh), 'Missing 11x11 mesh')
            print('K2 STEP paused')
            return
        require(phase not in ('complete', 'cancelled'), 'Premature end of print')
        time.sleep(.5)
    raise TimeoutError('Print never paused')


def resume_cancel(target):
    command('RESUME')
    for _ in range(240):
        state = sample({})
        xyz = state['gcode_move']['gcode_position'][:3]
        if (state['print_stats']['state'] == 'printing' and not state['pause_resume']['is_paused']
                and len(xyz) == 3 and all(abs(x-y) < .01 for x, y in zip(xyz, target))):
            break
        time.sleep(.5)
    else:
        raise TimeoutError('No expected motion after RESUME')
    command('M400')
    print('K2 STEP resumed motion')
    command('CANCEL_PRINT')
    command('M400')
    state = sample({})
    require(state['print_stats']['state'] == 'cancelled' and not state['virtual_sdcard']['is_active']
            and not state['pause_resume']['is_paused'] and not state['extruder']['target']
            and not state['heater_bed']['target'], 'Incomplete cancellation')
    print('K2 STEP cancelled')


def exercise(case):
    startup(case)
    if case in ('zero', 'small'):
        return
    cfs = case == 'cfs'
    if cfs:
        command('BOX_PRINT_MAP MAP=0:0,1:1')
    else:
        command('G28')
        command('M400')
        require(sample({})['toolhead']['homed_axes'] == 'xyz', 'Missing XYZ homing')
        print('K2 STEP homed')
    fixture = Path(__file__).with_name('print.gcode' if cfs else 'solo.gcode')
    Path('gcodes/print.gcode').write_text(fixture.read_text() + '\n' + 'G4 P200\n' * 400)
    command('SDCARD_PRINT_FILE FILENAME=print.gcode')
    wait_pause(cfs)
    resume_cancel((185, 185, 12) if cfs else (175, 175, 10))


if __name__ == '__main__':
    exercise(sys.argv[1])
