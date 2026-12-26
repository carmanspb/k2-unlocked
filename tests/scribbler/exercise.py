"""Virtual SD lifecycle shared by the host control and the ARM guest."""
import json
import math
import socket
import sys
import time
from pathlib import Path

from run import command, require, rpc, sample


def startup(case):
    for _ in range(240):
        time.sleep(.5)
        if not Path('api').exists():
            continue
        # The socket path can exist before the server starts listening.
        try:
            info = rpc('info')
        except (ConnectionRefusedError, FileNotFoundError):
            continue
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


def request(request_id, method, **params):
    return json.dumps(dict(id=request_id, method=method, params=params)).encode() + b'\x03'


def messages(client):
    pending = bytearray()
    while True:
        chunk = client.recv(65536)
        require(chunk, 'Klipper disconnected during warmup cancellation')
        pending.extend(chunk)
        while b'\x03' in pending:
            data, _, pending = pending.partition(b'\x03')
            yield json.loads(data)


def collect(stream, predicate, outputs):
    deadline = time.monotonic() + 180
    for message in stream:
        require(time.monotonic() < deadline, 'Warmup cancellation timed out')
        if 'id' in message:
            require('result' in message, str(message.get('error')))
        response = message.get('params', {}).get('response')
        if response is not None:
            outputs.append(response)
        if predicate(message):
            return


def assert_cancelled(state):
    require(state['print_stats']['state'] == 'cancelled' and not state['virtual_sdcard']['is_active']
            and not state['virtual_sdcard']['file_path'] and not state['pause_resume']['is_paused']
            and not state['extruder']['target'] and not state['heater_bed']['target'],
            'Incomplete cancellation')


def cancel_during_warmup():
    # Exercise the interruptible production bed-warmup wait before homing.
    # M104 activates the nozzle without enabling extrusion or blocking on heat.
    Path('gcodes/warmup.gcode').write_text(
        'M104 S150\nPRINT_WARMUP BED_TEMP=50 CHAMBER_TEMP=0\n'
        'RESPOND MSG="Scribbler warmup continued"\n')
    before = sample({})
    outputs, replies = [], set()
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(180)
        client.connect('api')
        stream = messages(client)
        client.sendall(request(1, 'gcode/subscribe_output'))
        collect(stream, lambda msg: msg.get('id') == 1, outputs)
        command('SDCARD_PRINT_FILE FILENAME=warmup.gcode')
        collect(stream, lambda msg: '// Waiting for the bed to settle at 50 C.' in outputs,
                outputs)
        state = sample({})
        display = rpc('objects/query', objects={'display_status': ['activity']})['status']
        require(state['virtual_sdcard']['is_active'] and state['print_stats']['state'] == 'printing'
                and state['heater_bed']['target'] == 50 and state['extruder']['target'] == 150
                and (display['display_status']['activity'] or {}).get('phase') in (
                    'heating_bed', 'cooling_bed', 'stabilizing_bed', 'soaking_bed'),
                'Did not reach interruptible print warmup')
        # Both callbacks become runnable before the first can own the G-code
        # mutex. Use the same webhooks transport as Moonraker, not CANCEL_PRINT.
        client.sendall(request(2, 'pause_resume/cancel') + request(3, 'pause_resume/cancel'))
        def both_replied(msg):
            if msg.get('id') in (2, 3):
                replies.add(msg['id'])
            return replies == {2, 3}
        collect(stream, both_replied, outputs)
        # Drain queued motion and observe responses before checking the state.
        client.sendall(request(4, 'gcode/script', script='M400'))
        collect(stream, lambda msg: msg.get('id') == 4, outputs)
    assert_cancelled(sample({}))
    require(outputs.count('// Canceling the print.') == 1, 'Duplicate CANCEL_PRINT cleanup')
    require(not any('Scribbler warmup continued' in line for line in outputs),
            'Virtual SD dispatched after cancellation')
    after = sample({})
    require(after['toolhead']['position'] == before['toolhead']['position']
            and not after['toolhead']['homed_axes'], 'Unexpected motion during cold cancellation')
    print('K2 STEP repeat warmup cancel')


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
    assert_cancelled(sample({}))
    print('K2 STEP cancelled')


def exercise(case):
    startup(case)
    if case in ('zero', 'small'):
        return
    cancel_during_warmup()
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
