"""Exercise real Klipper and the packaged Hardware Bus under nightly-only stimuli."""
import json
import os
import re
import select
import signal
import sys
import time
from pathlib import Path

import bus_faults as faults
import exercise as e
import measured_mesh
from run import require, rpc
from guest_runtime import LOG


def log_text():
    return LOG.read_text(errors='replace') if LOG.is_file() else ''


def bus_status():
    return rpc('objects/query', objects={'serial_485 serial485': None})['status']['serial_485 serial485']


def state():
    status = rpc('objects/query', objects={
        'motor_control': None, 'print_stats': None, 'virtual_sdcard': None,
        'pause_resume': None, 'box': None, 'toolhead': None})['status']
    bus = bus_status()
    return {
        'printer': rpc('info')['state'],
        'motor_ready': status['motor_control']['motor_ready'],
        'printing': status['virtual_sdcard']['is_active'],
        'print_state': status['print_stats']['state'],
        'layer': status['print_stats']['info']['current_layer'],
        'paused': status['pause_resume']['is_paused'],
        'recovery': status['box'].get('recovery'),
        'operation': status['box'].get('operation'),
        'generation': bus['client_generation'],
        'instance': bus['instance'],
        'connected': bus['connected'],
    }


def arm(case):
    print(faults.MARKER + case, flush=True)


def emit(case, outcome, **details):
    print('K2 FAULT RESULT ' + json.dumps(dict(case=case, outcome=outcome, **details),
                                         sort_keys=True), flush=True)


def start_print(units):
    adaptive = Path('/adaptive-mesh').is_file()
    (Path('gcodes') / e.FILE).write_text(e.smoke.print_file(True, adaptive=adaptive))
    before = rpc('objects/query', objects={'bed_mesh': None})['status']['bed_mesh'] if adaptive else None
    e.start(True, units, calibrate=adaptive)
    active = e.wait_active()
    e.verify_print_ready(active, full=not adaptive)
    if adaptive:
        result = rpc('objects/query', objects={'bed_mesh': None, 'configfile': ['settings']})['status']
        proof = measured_mesh.verify_adaptive(result['bed_mesh'], result['configfile']['settings']['bed_mesh'],
                                              [140,140], [172,152], before['profiles']['default'])
        print(measured_mesh.ADAPTIVE_MARKER + json.dumps(proof, sort_keys=True), flush=True)
    else:
        require(active['bed_mesh']['probed_matrix'] == e.smoke.points(), 'Saved mesh changed')
        print('K2 STEP saved mesh reused')
    return active


def verify_recovery(before, address, function, mode, phase):
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        current = state()
        require(current['printer'] == 'ready' and current['motor_ready'],
                'Recoverable disturbance stopped the printer')
        if phase in ('active', 'change'):
            require(current['print_state'] == 'printing', 'Print stopped before recovery')
        proof = faults.recovery(log_text()[before:], address, function, mode)
        if proof:
            return proof
        if phase == 'change':
            require((current['operation'] or {}).get('kind') == 'change',
                    'Tool change ended before the injected recovery was verified')
        time.sleep(.15)  # test observation cadence, not transport timing
    raise TimeoutError('No verified recovery of original wire lease')


def mcu_snapshot():
    names = ('mcu', 'mcu nozzle_mcu')
    status = rpc('objects/query', objects={name: None for name in names})['status']
    keys = ('send_seq', 'receive_seq', 'ready_bytes', 'upcoming_bytes')
    return {name: {key: int(status[name]['last_stats'][key]) for key in keys} for name in names}


def mcu_drained(before):
    current = mcu_snapshot()
    return all(current[name]['send_seq'] > baseline['send_seq']
               and current[name]['receive_seq'] >= current[name]['send_seq']
               and not current[name]['ready_bytes'] and not current[name]['upcoming_bytes']
               for name, baseline in before.items())


def wait_shutdown(reason, mcu_before=None):
    deadline = time.monotonic() + 180
    shutdown_seen = None
    while time.monotonic() < deadline:
        info = rpc('info')
        if info['state'] == 'shutdown':
            actual = info['state_message']
            require(reason.lower() in actual.lower(), 'Unexpected shutdown: ' + actual)
            if shutdown_seen is None:
                shutdown_seen = time.monotonic()
            observed = state()
            # The state message can precede other callbacks and serial TX.
            # Wait for real revocation and a fresh drained serial boundary,
            # not a fixed delay. The host independently decodes actual wire.
            revoked = not observed['motor_ready'] and not observed['printing']
            if revoked and (mcu_before is None or mcu_drained(mcu_before)):
                return dict(reason=actual, state=observed,
                            shutdown_observation_s=time.monotonic() - shutdown_seen)
            # Klipper publishes serial stats once per second. This is only
            # a bounded test evidence collection window, not motion authority.
            if time.monotonic() - shutdown_seen >= 5:
                raise TimeoutError('Missing revoked authority or acknowledged MCU serial drain')
        time.sleep(.15)
    raise TimeoutError('Missing protective shutdown')


def wait_filament_pause():
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        observed = state()
        require(observed['printer'] == 'ready' and observed['motor_ready'],
                'CFS path failure caused unrelated motor/transport shutdown')
        if observed['paused'] and observed['print_state'] == 'paused':
            require(faults.jam_recovery(observed),
                    'Missing actionable slot-B feed-path recovery')
            return observed
        require(observed['print_state'] != 'complete', 'Tool change ignored injected jam')
        time.sleep(.15)
    raise TimeoutError('Missing CFS filament pause')


def restart_case(fault, units, stage):
    checkpoint = Path('/tmp/nightly-standby-before.json')
    current = state()
    require(current['connected'] and current['motor_ready'] and not current['printing'],
            'Service restart is not at verified standby')
    if stage is None:
        arm(fault)
        checkpoint.write_text(json.dumps(current))
        return
    require(stage == 'after-restart', 'Unknown service restart stage')
    prior = json.loads(checkpoint.read_text())
    require(current['instance'] != prior['instance'], 'New daemon instance not established')
    start_print(units)
    e.finish_print()
    emit(fault, 'complete', before=prior, after_restart=current, state=state())


def daemon_loss(fault, kind, phase, daemon_pid):
    prior = state()
    require(prior['connected'] and prior['motor_ready'], 'Service was not healthy')
    require(prior['printing'] == (phase == 'active'), 'Wrong service fault phase')
    baseline = mcu_snapshot() if phase == 'active' else None
    arm(fault)
    sig = signal.SIGKILL if kind == 'crash' else signal.SIGSTOP
    os.kill(daemon_pid, sig)
    print('K2 FAULT SIGNAL ' + sig.name, flush=True)
    # True loss is fail-stop in the current client, including standby.
    proof = wait_shutdown('Motor bus disconnected', baseline)
    if kind == 'hang':
        # Dispose of the frozen process after observing loss; never resume
        # old wire work or claim automatic service recovery.
        os.kill(daemon_pid, signal.SIGKILL)
    emit(fault, 'shutdown', before=prior, **proof)


def recover_wire(fault, kind, phase, expected, before, address, units):
    mode = {'trailing-crc': 2, 'chatter': 4, 'proxy': 1}[kind]
    if fault == 'active-chatter':
        # Actual optional side-reader command. The genuine side-reader
        # identity is verified independently; no tag is fitted in this fixture.
        with e.Webhooks() as client:
            ids = client.send(('gcode/script', {'script': 'RFID_READER_READ'}))
            proof = verify_recovery(before, address, 0x0c, mode, phase)
            client.expect(ids)
            rfid_outputs = client.outputs
            require(any('Side RFID reader:' in line for line in rfid_outputs),
                    'Optional RFID attempt produced no explicit outcome')
    else:
        proof = verify_recovery(before, 1 if kind == 'proxy' else address,
                                0x0a if kind == 'proxy' else 0x0c, mode, phase)
        rfid_outputs = []
    if phase == 'standby':
        start_print(units)
    e.finish_print()
    emit(fault, expected, recovery=proof, state=state(), rfid_outputs=rfid_outputs)


def standby_snapshot():
    current = state()
    bus = bus_status()
    current['counters'] = {key: bus[key] for key in faults.STANDBY_COUNTERS}
    return current


def wait_standby_receipt():
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        current = state()
        require(current['printer'] == 'ready' and current['motor_ready']
                and current['connected'], 'Standby pulse interrupted service')
        if select.select([sys.stdin], [], [], .15)[0]:
            line = sys.stdin.readline().strip()
            token = line.removeprefix(faults.STANDBY_ACK)
            require(line.startswith(faults.STANDBY_ACK)
                    and re.fullmatch('[0-9a-f]{64}', token), 'Invalid standby receipt')
            return token
    raise TimeoutError('No receiver-verified fresh standby protection query')


def standby_chatter(fault, units):
    before = standby_snapshot()
    arm(fault)
    token = wait_standby_receipt()
    after = standby_snapshot()
    require(faults.standby_continued(before, after), 'Standby service did not continue cleanly')
    start_print(units)
    e.finish_print()
    emit(fault, 'complete', standby_before=before, standby_after=after,
         standby_ack=token, state=state())


def wire_fault(fault, kind, phase, expected, address, units):
    if fault == 'standby-mdly':
        standby_chatter(fault, units)
        return
    if phase == 'change':
        e.wait_for('production tool change', lambda s: e.same_file(s)
                   and (s['box']['operation'] or {}).get('kind') == 'change'
                   and (s['box']['operation'] or {}).get('state') == 'running')
    before = len(log_text())
    baseline = mcu_snapshot() if kind in ('storm', 'gpio', *faults.MOTOR_FAULTS) else None
    arm(fault)
    if kind in faults.MOTOR_FAULTS:
        proof = wait_shutdown('unverified protection', baseline)
        if kind == 'motor-late':
            print(faults.MOTOR_LATE_MARKER, flush=True)
            if not select.select([sys.stdin], [], [], 180)[0]:
                raise TimeoutError('Missing late response receiver verification')
            require(sys.stdin.readline().strip() == faults.MOTOR_LATE_ACK,
                    'Missing late response receiver verification')
            observed = state()
            require(observed['printer'] == 'shutdown' and not observed['motor_ready']
                    and not observed['printing'], 'Late reply changed revoked authority')
            proof['late_verified'] = True
        emit(fault, 'shutdown', **proof)
    elif kind == 'storm':
        emit(fault, 'shutdown', **wait_shutdown('unverified protection', baseline))
    elif kind == 'gpio':
        emit(fault, 'shutdown', **wait_shutdown('lease_conflict', baseline))
    elif kind == 'jam':
        emit(fault, 'paused', state=wait_filament_pause())
    else:
        recover_wire(fault, kind, phase, expected, before, address, units)


def exercise(model, case, scenario, units, fault, daemon_pid, stage=None):
    units = int(units)
    daemon_pid = int(daemon_pid)
    kind, phase, expected = faults.CASES[fault]
    require(case == 'cfs' and scenario == 'smoke' and units == 1,
            'Fault cases require the reviewed one-CFS smoke fixture')
    e.startup(case, units)
    address = 0x84 if model == 'K2Plus' else 0x81
    if kind == 'restart':
        restart_case(fault, units, stage)
        return
    if phase == 'startup':
        proof = verify_recovery(0, 1, 0x0a, 1, phase)
        start_print(units)
        e.finish_print()
        emit(fault, 'complete', recovery=proof, state=state())
        return
    # Standby wire disturbances are tested after a real completed print.
    # Standby service loss is tested before motion to isolate safe-state policy.
    if phase != 'standby' or kind not in ('crash', 'hang'):
        start_print(units)
    if phase == 'standby' and kind not in ('crash', 'hang'):
        e.finish_print()
    if kind in ('crash', 'hang'):
        daemon_loss(fault, kind, phase, daemon_pid)
    else:
        wire_fault(fault, kind, phase, expected, address, units)


if __name__ == '__main__':
    exercise(*sys.argv[1:])
