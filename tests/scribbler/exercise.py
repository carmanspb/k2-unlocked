"""Production Macro/Virtual SD lifecycle exercised through Klipper webhooks."""
import hashlib
import json
import math
import re
import shutil
import socket
import sys
import time
from pathlib import Path

from run import command, require, rpc, sample
import topology
import smoke
import measured_mesh
import refill_case

FILE = 'real-print.gcode'
BED_PHASES = {'heating_bed', 'cooling_bed', 'stabilizing_bed', 'soaking_bed'}
SENSOR = 'filament_switch_sensor filament_sensor'


def terminal_motor_failure(log=None):
    # Native Hardware Bus startup does not retry a terminal failed step.
    # Report the actual Klipper reason instead of waiting a full timeout.
    if not Path('/genuine-controller').is_file():
        return
    if log is None:
        path = Path('klippy.log')
        if not path.is_file():
            return
        log = path.read_text(errors='replace')
    failures = re.findall(r'^.*motor control startup failed while ([^\n]+)', log, re.M)
    if failures:
        raise RuntimeError('Genuine motor startup: ' + failures[-1])
    steps = re.findall(r'^.*startup step failed: ([a-z_]+)', log, re.M)
    if steps:
        raise RuntimeError('Genuine motor startup failed: ' + steps[-1])


READINESS_MARKER = 'K2 CFS EARLY ADMISSION '


def verify_initializing_admission(model, units, before):
    """Try the real print start while discovered multi-unit preload is pending."""
    box = before['box']
    require(box['topology_ready'] and not box['cfs_ready'] and box['startup_phase'] == 'initializing',
            'Expected discovered but unready CFS topology')
    online = [unit['address'] for unit in box['boxes'] if unit['online']]
    require(online == list(range(1, units+1)), 'Expected actual discovered CFS units')
    require(not before['virtual_sdcard']['is_active'] and not before['virtual_sdcard']['file_path'],
            'Startup admission control did not begin idle')
    fixture = Path(__file__).with_name('fixtures') / f'{model}-cfs.gcode'
    shutil.copyfile(fixture, Path('gcodes') / FILE)
    with Webhooks() as client:
        ids = client.send(('gcode/script', {'script': start_command(True, before, units)}))
        replies = client.wait(ids)
        require(len(replies) == 1 and 'error' in replies[0] and
                'CFS is initializing' in str(replies[0]['error']),
                'Premature print admission was not specifically rejected')
    after = snapshot()
    require(not after['virtual_sdcard']['is_active'] and not after['virtual_sdcard']['file_path']
            and after['box'].get('operation') == before['box'].get('operation'),
            'Rejected startup command changed active job or operation')
    print(READINESS_MARKER + json.dumps(dict(units=units, online=online, phase='initializing',
          rejected=True, no_job=True, operation_unchanged=True), sort_keys=True), flush=True)


MULTICFS_MARKER = 'K2 MULTICFS '


def startup_link_reclaim(model, units):
    """Only an actual per-unit UART cut: do not call this a power cycle."""
    require(units == 4, 'Expected four-unit link control')
    initial = snapshot()['box']
    require(initial['topology_ready'] and not initial['cfs_ready']
            and initial['startup_phase'] == 'initializing',
            'Fourth-unit control missed the actual initializing interval')
    addresses = json.loads(Path('state/filament_box.json').read_text())['addresses']
    topology.evidence(units, addresses)
    physical = next(i + 1 for i in range(units) if topology.unit_uid(i) == addresses['4'])
    action(f'cfs-link-off-{physical}')
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        current = snapshot()
        box = current['box']
        online = [unit['address'] for unit in box['boxes'] if unit['online']]
        if online == [1, 2, 3] and not box['cfs_ready']:
            require(not current['virtual_sdcard']['is_active'] and not current['virtual_sdcard']['file_path'],
                    'Lost startup link admitted a print')
            with Webhooks() as client:
                ids = client.send(('gcode/script', {'script': start_command(True, current, units)}))
                replies = client.wait(ids)
            blocker = box.get('startup_error') or 'CFS is initializing'
            require(len(replies) == 1 and 'error' in replies[0]
                    and blocker in str(replies[0]['error']),
                    'Expected specific CFS startup rejection while fourth unit offline')
            after = snapshot()
            require(not after['virtual_sdcard']['is_active'] and not after['virtual_sdcard']['file_path']
                    and after['box'].get('operation') == box.get('operation'),
                    'Rejected command changed job or operation')
            break
        time.sleep(.15)
    else:
        raise TimeoutError('No observed isolated fourth-unit startup link loss')
    action(f'cfs-link-on-{physical}')
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        recovered = snapshot()
        box = recovered['box']
        if box['cfs_ready'] and [unit['address'] for unit in box['boxes'] if unit['online']] == [1, 2, 3, 4]:
            observed = json.loads(Path('state/filament_box.json').read_text())['addresses']
            require(observed == addresses and recovered['motor_control']['motor_ready'],
                    'Reappearance changed identity or lost motor readiness')
            print(MULTICFS_MARKER + json.dumps(dict(case='startup-link-reclaim', units=units,
                  addresses=addresses, recovered=observed, physical=physical, offline=4,
                  online_during=[1, 2, 3], rejected=True, no_job=True, same_uid=True, scope='uart-link-only'),
                  sort_keys=True), flush=True)
            return
        time.sleep(.15)
    raise TimeoutError('Fourth unit did not reclaim the original UID and readiness')


def startup_topology_ready(case, units, state, last_phase):
    require(not state['toolhead']['homed_axes'], 'Expected cold startup')
    # Older candidates expose only driver_ready and data_ready.
    box = state['box']
    if case in ('solo', 'cfs') and 'cfs_ready' in box:
        phase = box.get('startup_phase')
        if phase != last_phase:
            print('K2 CFS startup', phase, flush=True)
            last_phase = phase
        require(phase != 'error', box.get('startup_error') or 'CFS initialization failed')
        if box['cfs_ready'] is not True:
            return False, last_phase
    if case == 'solo':
        if not state['box']['driver_ready']:
            return False, last_phase
        require(not any(unit['online'] for unit in state['box']['boxes']),
                'Unexpected CFS in external-spool topology')
        print('K2 STEP no CFS cold discovery')
    if case == 'cfs':
        if not state['box']['data_ready']:
            return False, last_phase
        if units:
            online = sum(unit['online'] for unit in state['box']['boxes'])
            if online < units:
                return False, last_phase
            require(online == units, 'Unexpected detected CFS topology')
            print('K2 TOPOLOGY ' + json.dumps(topology.discover(units, state['box'])))
    return True, last_phase


def startup(case, units=0, multicfs=None):
    last_phase = None
    check_admission = case == 'cfs' and units > 1 and Path('/genuine-controller').is_file()
    admission_checked = False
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
        if check_admission and not admission_checked:
            box = state['box']
            if (box.get('startup_phase') == 'initializing' and box.get('topology_ready')
                    and sum(unit['online'] for unit in box['boxes']) == units):
                verify_initializing_admission(Path('/model').read_text().strip(), units, state)
                admission_checked = True
                if multicfs == 'multicfs-startup-link-reclaim':
                    startup_link_reclaim(Path('/model').read_text().strip(), units)
                    # Re-sample after live link restoration rather than reuse
                    # the pre-intervention readiness snapshot.
                    continue
        if case == 'zero':
            require(not state['motor_control']['motor_ready'], 'Zero calibration accepted')
            log = Path('klippy.log').read_text(errors='replace')
            if ('param_elec_offset_err_deg calibration value is near-zero (0.000000)' in log
                    and 'Motor calibration could not be verified' in log):
                print('K2 STEP rejected zero')
                return
            terminal_motor_failure(log)
        elif not state['motor_control']['motor_ready']:
            terminal_motor_failure()
        elif state['motor_control']['motor_ready']:
            ready, last_phase = startup_topology_ready(case, units, state, last_phase)
            if not ready:
                continue
            if check_admission:
                require(admission_checked, 'No observed multi-unit initializing admission window')
            print('K2 STEP motors ready')
            return
    raise TimeoutError(f'MCU, motor or CFS startup incomplete (last CFS phase: {last_phase})')


def request(request_id, method, **params):
    return json.dumps(dict(id=request_id, method=method, params=params)).encode() + b'\x03'


def messages(client):
    pending = bytearray()
    while True:
        chunk = client.recv(65536)
        require(chunk, 'Klipper disconnected during lifecycle test')
        pending.extend(chunk)
        while b'\x03' in pending:
            data, _, pending = pending.partition(b'\x03')
            yield json.loads(data)


class Webhooks:
    """Capture actual G-code output and asynchronous request outcomes."""
    def __init__(self, timeout=600):
        self.timeout = timeout

    def __enter__(self):
        self.client = socket.socket(socket.AF_UNIX)
        self.client.settimeout(self.timeout)
        try:
            self.client.connect('api')
            self.stream = messages(self.client)
            self.outputs, self.replies = [], {}
            self.next_id = 1
            ids = self.send(('gcode/subscribe_output', {}))
            self.expect(ids)
            return self
        except BaseException:
            self.client.close()
            raise

    def __exit__(self, *_):
        self.client.close()

    def send(self, *requests):
        first = self.next_id
        self.next_id += len(requests)
        ids = list(range(first, self.next_id))
        self.client.sendall(b''.join(request(i, method, **params)
                                     for i, (method, params) in zip(ids, requests)))
        return ids

    def wait(self, ids):
        deadline = time.monotonic() + self.timeout
        while not all(i in self.replies for i in ids):
            message = next(self.stream)
            require(time.monotonic() < deadline, 'Webhooks response timed out')
            if 'id' in message:
                self.replies[message['id']] = message
            response = message.get('params', {}).get('response')
            if response is not None:
                self.outputs.append(response)
        return [self.replies.pop(i) for i in ids]

    def expect(self, ids):
        for reply in self.wait(ids):
            require('result' in reply, str(reply.get('error')))

    def barrier(self):
        self.expect(self.send(('gcode/script', {'script': 'M400'})))


def snapshot():
    state = sample({})
    extra = rpc('objects/query', objects={'display_status': ['activity'],
                                         SENSOR: None,
                                         'heater_generic chamber_heater': ['target']})['status']
    state.update(extra)
    Path('last.json').write_text(json.dumps(state, indent=2))
    return state


def thermal_report(state, guest_time):
    # Reuse the existing objects/query snapshot. No new RPC, G-code or
    # controller operation; report the guest's measured value, actual target
    # and commanded PWM rather than inferring them from a UI phase.
    activity = state.get('display_status', {}).get('activity') or {}
    return dict(guest_monotonic=guest_time, phase=activity.get('phase'),
                activity_message=activity.get('message'),
                extruder={k: state['extruder'].get(k) for k in ('temperature', 'target', 'power')},
                bed={k: state['heater_bed'].get(k) for k in ('temperature', 'target', 'power')})


def wait_for(label, predicate, timeout=1200):
    deadline = time.monotonic() + timeout
    previous = None
    last_thermal = None
    genuine = Path('/genuine-controller').is_file()
    while time.monotonic() < deadline:
        state = snapshot()
        current = (state['print_stats']['state'], phase(state),
                   state['print_stats']['info']['current_layer'])
        changed = previous != current
        if changed:
            print('K2 STATE', label, *current, flush=True)
            previous = current
        if genuine and current[1] in ('heating_nozzle', 'cooling_nozzle',
                                      'cooling_nozzle_to_probe', 'waiting_for_nozzle'):
            now = time.monotonic()
            if changed or last_thermal is None or now - last_thermal >= 5:
                print('K2 THERMAL ' + json.dumps(thermal_report(state, now)), flush=True)
                last_thermal = now
        if predicate(state):
            return state
        print_state = state['print_stats']['state']
        require(print_state not in ('complete', 'cancelled'),
                f'Print ended before {label}: {print_state}')
        time.sleep(.15)
    raise TimeoutError('Missing ' + label)


def same_file(state):
    return Path(state['virtual_sdcard'].get('file_path') or '').name == FILE


def phase(state):
    return (state.get('display_status', {}).get('activity') or {}).get('phase')


def printing(state):
    return (same_file(state) and state['virtual_sdcard']['is_active']
            and state['print_stats']['state'] == 'printing'
            and (state['print_stats']['info']['current_layer'] or 0) >= 1
            and state['print_stats']['filament_used'] > 0
            and state['toolhead']['homed_axes'] == 'xyz')


def start_command(cfs, state, units=0, selected=None):
    if cfs:
        mapping = ','.join(f'{tool}:{slot}' for tool, slot in (topology.mapping(units or 1) if selected is None else selected).items())
    else:
        slots = [slot['index'] for slot in state['box']['slots'] if slot['external']]
        require(len(slots) == 1, 'Expected one external spool slot')
        mapping = f'0:{slots[0]}'
    return f'BOX_PRINT_START FILENAME="{FILE}" MAP={mapping}'


def start(cfs, units=0, calibrate=False, selected=None):
    command(f'BOX_PRINT_INFO FILENAME="{FILE}"')
    state = snapshot()
    info = state['box']['print_info']
    expected = {0, 1} if cfs else {0}
    require({tool['tool'] for tool in info['tools']} == expected,
            'Slicer metadata does not identify the fixture tools')
    command(start_command(cfs, state, units, selected) + (' CALIBRATE=1' if calibrate else ''))


def warmup():
    return wait_for('production START_PRINT bed wait', lambda s: (
        same_file(s) and s['virtual_sdcard']['is_active']
        and s['print_stats']['state'] == 'printing' and s['heater_bed']['target'] == 50
        and (s['print_stats']['info']['current_layer'] or 0) == 0
        and phase(s) in BED_PHASES))


def assert_finished(state, expected):
    require(state['print_stats']['state'] == expected
            and not state['virtual_sdcard']['is_active'] and not state['virtual_sdcard']['file_path']
            and not state['pause_resume']['is_paused'] and not state['extruder']['target']
            and not state['heater_bed']['target']
            and not state.get('heater_generic chamber_heater', {}).get('target'),
            'Incomplete ' + expected)


def cancel(label, repeats=1):
    with Webhooks() as api:
        ids = api.send(*[('pause_resume/cancel', {})] * repeats)
        api.expect(ids)
        api.barrier()
    state = snapshot()
    assert_finished(state, 'cancelled')
    # Cancellation can legitimately park the head. Check for movement only
    # after the real cleanup and barrier have completed.
    settled = snapshot()
    assert_finished(settled, 'cancelled')
    require(settled['toolhead']['position'] == state['toolhead']['position'],
            'Unexpected post-cancel motion')
    require(api.outputs.count('// Canceling the print.') == 1, 'Duplicate/missing CANCEL_PRINT cleanup')
    print('K2 STEP ' + label)
    return state


def cancel_during_warmup(cfs, units=0):
    start(cfs, units)
    warmup()
    state = cancel('repeat production warmup cancel', repeats=2)
    require((state['print_stats']['info']['current_layer'] or 0) == 0,
            'Cancelled START_PRINT reached actual model layers')


def guards(cfs, model, label, paused=False, units=0, timeout=600):
    before = snapshot()
    scripts = [(start_command(cfs, before, units), 'Finish or cancel the current print first'),
               ('CALIBRATE_CUT_POS', ('Motor service is unavailable during a print',
                                      'Motor service is unavailable during homing')),
               ('NOZZLE_PID TARGET=200', 'Nozzle PID calibration requires an idle printer'),
               ('BEDPID TARGET=50', 'Bed PID calibration requires an idle printer'),
               ('INPUT_SHAPING', 'Input shaping requires an idle printer')]
    if model == 'K2Plus':
        scripts.append(('BELT_TENSION CONFIRM=1', 'requires an idle printer'))
    with Webhooks(timeout) as api:
        replies = api.wait(api.send(*[('gcode/script', {'script': script})
                                     for script, _ in scripts]))
    for reply, (script, expected) in zip(replies, scripts):
        reasons = (expected,) if isinstance(expected, str) else expected
        require(any(reason in str(reply.get('error', '')) for reason in reasons),
                f'Unexpected guard response for {script}: {reply}')
    after = snapshot()
    require(same_file(after) and after['print_stats']['state'] == ('paused' if paused else 'printing'),
            'Conflicting command changed the active print')
    if paused:
        require(after['toolhead']['position'] == before['toolhead']['position'],
                'Conflicting calibration moved the paused printer')
    print('K2 STEP ' + label)


def pause():
    rpc('pause_resume/pause')
    command('M400')
    state = wait_for('webhooks pause', lambda s: same_file(s) and s['print_stats']['state'] == 'paused'
                     and s['pause_resume']['is_paused'] and not s['virtual_sdcard']['is_active'])
    print('K2 STEP paused by webhooks')
    return state


def resume(before):
    rpc('pause_resume/resume')
    wait_for('movement after webhooks resume', lambda s: printing(s)
             and not s['pause_resume']['is_paused']
             and s['virtual_sdcard']['file_position'] > before['virtual_sdcard']['file_position']
             and s['print_stats']['filament_used'] > before['print_stats']['filament_used'])
    print('K2 STEP resumed motion')


def action(name):
    # The isolated host runner observes this fixed action and invokes QMP on
    # the corresponding emulator. The guest verifies real device telemetry.
    print('K2 ACTION ' + name, flush=True)


def external_runout():
    action('external-out')
    state = wait_for('real sensor-driven pause', lambda s: same_file(s)
                     and not s[SENSOR]['filament_detected'] and s[SENSOR]['enabled']
                     and s['print_stats']['state'] == 'paused' and s['pause_resume']['is_paused'])
    command('M400')
    print('K2 STEP external sensor runout paused')
    return state


def external_refill():
    action('external-in')
    wait_for('external filament replenished', lambda s: s[SENSOR]['filament_detected'])
    print('K2 STEP external sensor replenished')


def verify_print_ready(state, full=False):
    mesh = state['bed_mesh']['probed_matrix']
    require(len(mesh) >= 2 and all(len(row) >= 2 and all(map(math.isfinite, row)) for row in mesh),
            'Missing finite production bed mesh')
    if full:
        require(len(mesh) == 11 and all(len(row) == 11 for row in mesh),
                'Fresh production print did not probe its full 11 x 11 mesh')
    require(state['extruder']['target'] == 220 and state['heater_bed']['target'] == 50,
            'Missing print temperatures')
    print('K2 STEP production homed and meshed')


def wait_active():
    return wait_for('real first layer extrusion', printing)


def finish_print():
    state = wait_for('normal END_PRINT', lambda s: s['print_stats']['state'] == 'complete',
                     timeout=2400)
    assert_finished(state, 'complete')
    require(state['print_stats']['info']['current_layer'] == 3
            and state['print_stats']['filament_used'] > 0, 'Missing print layers or extrusion')
    print('K2 STEP production complete')


def refill_profile(slot, **params):
    return rpc('box/api/profile', request=dict(api_version=1, slot=slot, **params))


def profile_ok(response):
    require(response.get('ok') is True, str(response.get('error')))
    return {key: response[key] for key in ('slot', 'identity', 'topology', 'revision', 'profile')}


def profile_error(response, code):
    require(response.get('ok') is False and response.get('error', {}).get('code') == code,
            'Unexpected profile/motion guard: ' + str(response))
    return code


def source_slot(state, slot=0):
    return next(item for item in state['box']['slots'] if item['index'] == slot)


def hotend_identity():
    value = json.loads(Path('state/filament_box.json').read_text())['runtime']['hotend_filament']
    return {key: value[key] for key in ('slot', 'material', 'color', 'temperature')}


def prepare_source_refill(model, units, destination):
    require(model == 'K2Plus' and units == 1 and Path('/genuine-controller').is_file()
            and Path('/adaptive-mesh').is_file(), 'Exact genuine measured Plus refill profile required')
    require(not snapshot()['virtual_sdcard']['is_active'], 'Refill setup requires idle guest')
    # Establish known original print profiles through the real metadata CAS,
    # not by writing the persisted state or assuming a tag was read.
    for slot, color in ((0, '#FFFFFF'), (1, '#1E88E5')):
        profile = profile_ok(refill_profile(slot))
        profile_ok(refill_profile(slot, topology=profile['topology'], if_revision=profile['revision'],
                                  changes=dict(material='PLA', color=color, target_temp=220)))
    command('_BOX_SET_RFID_INSERT_READING ENABLE=1')
    require(snapshot()['box']['rfid_insert_reading_enabled'] is True, 'Actual insert RFID policy not enabled')
    destination.write_text(refill_case.print_file())
    saved_mesh = rpc('objects/query', objects={'bed_mesh': None})['status']['bed_mesh']['profiles']['default']
    start(True, units, calibrate=True)
    active = wait_for('source A genuine first layer', lambda st: (
        printing(st) and st['box']['loaded_slot'] == 0
        and st['box']['filament_detected'] is True and source_slot(st)['present']))
    verify_print_ready(active)
    mesh = rpc('objects/query', objects={'bed_mesh': None, 'configfile': ['settings']})['status']
    proof = measured_mesh.verify_adaptive(mesh['bed_mesh'], mesh['configfile']['settings']['bed_mesh'],
                                         refill_case.LOWER, refill_case.UPPER, saved_mesh)
    print(measured_mesh.ADAPTIVE_MARKER + json.dumps(proof, sort_keys=True), flush=True)
    old = profile_ok(refill_profile(0))
    target = profile_ok(refill_profile(1))
    hotend = hotend_identity()
    require(hotend == dict(slot=0, material='PLA', color='#FFFFFF', temperature=220),
            'Initial print hotend does not own original source')
    initial_mapping = active['box']['print_mapping']
    return old, target, hotend, initial_mapping


def edit_refilled_source(old, hotend, initial_mapping):
    action(refill_case.ACTIONS[0])
    removed = wait_for('CFS source depleted but old tail still loaded', lambda st: (
        printing(st) and not source_slot(st)['present'] and st['box']['loaded_slot'] == 0
        and st['box']['filament_detected'] is True and (st['box']['runout'] or {}).get('loaded_slot') == 0))
    require(not removed['box']['runout']['chain'], 'Unexpected automatic recovery candidate before refill')
    action(refill_case.ACTIONS[1])
    before_live = wait_for('physically refilled source metadata becomes available while printing', lambda st: (
        printing(st) and source_slot(st)['present'] and source_slot(st)['rfid_pending']
        and not source_slot(st)['rfid_identified'] and st['box']['filament_detected'] is True
        and st['box']['loaded_slot'] == 0 and st['box']['runout_profile_editable_slots'] == [0]))
    require((before_live['box']['runout'] or {}).get('chain') == [],
            'Consumed source unexpectedly changed recovery match')
    before = profile_ok(refill_profile(0, refill=True))
    require(before['revision'] == source_slot(before_live)['runout_profile_revision']
            and before['topology'] == source_slot(before_live)['runout_profile_topology']
            and not before['profile']['material'] and not before['profile']['color'],
            'New inlet must not inherit the consumed spool profile')
    # Negative controls: an old revision, another inlet and a motion command
    # cannot be accepted under the narrow metadata-only authorization.
    stale = profile_error(refill_profile(0, refill=True, topology=before['topology'],
                          if_revision=old['revision'], changes={'name': 'stale'}), 'profile_conflict')
    other = profile_error(refill_profile(1, refill=True), 'print_slot_locked')
    api = rpc('box/api/info', request={'api_version': 1})
    require(api.get('ok') is True, 'Missing production CFS API session')
    load = profile_error(rpc('box/api/submit', request=dict(api_version=1,
        request_id=api['next_request_id'], operation='load', slot=0, topology=before['topology'])), 'printing')
    saved = profile_ok(refill_profile(0, refill=True, topology=before['topology'],
                                     if_revision=before['revision'], changes=refill_case.CHANGES))
    after = wait_for('new metadata saved independently while original tail is loaded', lambda st: (
        printing(st) and source_slot(st)['present'] and not source_slot(st)['rfid_pending']
        and source_slot(st)['name'] == refill_case.CHANGES['name']
        and st['box']['loaded_slot'] == 0 and st['box']['filament_detected'] is True))
    after_hotend = hotend_identity()
    require(after_hotend == hotend and after['box']['print_mapping'] == initial_mapping
            and (after['box']['runout'] or {}).get('chain') == [],
            'Refilled metadata changed the outgoing tail identity or active assignment')
    edited_position = after['virtual_sdcard']['file_position']
    return dict(removed=removed, before_live=before_live, before=before, saved=saved,
                after=after, after_hotend=after_hotend, stale=stale, other=other,
                load=load, edited_position=edited_position)


def finish_source_refill(destination, old, target, hotend, initial_mapping, edit):
    removed, before_live, before, saved, after, after_hotend, stale, other, load, edited_position = (
        edit[key] for key in ('removed', 'before_live', 'before', 'saved', 'after', 'after_hotend',
                              'stale', 'other', 'load', 'edited_position'))
    action(refill_case.ACTIONS[2])
    continued = wait_for('planned T1 after actual source tail purge', lambda st: (
        printing(st) and st['print_stats']['info']['current_layer'] >= 2
        and st['box']['print_mapping']['active_tool'] == 1
        and st['box']['print_mapping']['active_slot'] == 1
        and st['box']['loaded_slot'] == 1 and st['box']['filament_detected'] is True))
    require(continued['virtual_sdcard']['file_position'] > edited_position,
            'Planned print did not continue beyond metadata edit')
    # Use actual Webhooks pause/resume after the old-tail recovery, not an
    # artificial resume during uncleared filament or an active mutation.
    paused = pause()
    require(paused['box']['loaded_slot'] == 1 and not (paused['box']['recovery'] or {}).get('blocked'),
            'Cannot resume an unresolved old-tail recovery')
    resume(paused)
    finish_print()
    final_profile = profile_ok(refill_profile(0))
    log = Path('klippy.log').read_text(errors='replace')
    require('CFS tail ejection allowance:' in log and 'purging its leftover filament' in log,
            'Missing production old-tail purge, cannot count a normal unload')
    evidence = dict(case=refill_case.SCENARIO,
        fixture_sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),
        old=old, target=target, before=before, saved=saved, old_hotend=hotend, after_hotend=after_hotend,
        guards=dict(stale=stale, other=other, load=load), edited_position=edited_position,
        removed=dict(source_present=source_slot(removed)['present'],
                     source_loaded=removed['box']['loaded_slot'] == 0, head=removed['box']['filament_detected'],
                     printing=printing(removed)),
        before_live=dict(editable=before_live['box']['runout_profile_editable_slots'],
                         pending=source_slot(before_live)['rfid_pending'],
                         source_loaded=before_live['box']['loaded_slot'] == 0,
                         head=before_live['box']['filament_detected'], chain=before_live['box']['runout']['chain']),
        after_live=dict(source_present=source_slot(after)['present'], pending=source_slot(after)['rfid_pending'],
                        source_loaded=after['box']['loaded_slot'] == 0, head=after['box']['filament_detected'],
                        chain=after['box']['runout']['chain'], printing=printing(after)),
        mapping_unchanged=after['box']['print_mapping'] == initial_mapping,
        continued=dict(slot=continued['box']['loaded_slot'], tool=continued['box']['print_mapping']['active_tool'],
                       position=continued['virtual_sdcard']['file_position'], printing=printing(continued)),
        resume=True, completed=True, final_profile=final_profile)
    require(refill_case.valid_guest(evidence), 'Incomplete genuine source-refill guest evidence')
    print(refill_case.MARKER + json.dumps(evidence, sort_keys=True), flush=True)


def source_refill(model, units, destination):
    old, target, hotend, initial_mapping = prepare_source_refill(model, units, destination)
    edit = edit_refilled_source(old, hotend, initial_mapping)
    finish_source_refill(destination, old, target, hotend, initial_mapping, edit)


def adaptive_diagnostic_print(cfs, units, destination):
    require(cfs and Path('/genuine-controller').is_file() and Path('/adaptive-mesh').is_file(),
            'Local adaptive diagnostic requires genuine measured calibration')
    destination.write_text(smoke.print_file(True, adaptive=True))
    before = rpc('objects/query', objects={'bed_mesh': None})['status']['bed_mesh']
    start(True, units, calibrate=True)
    active = wait_active()
    verify_print_ready(active)
    result = rpc('objects/query', objects={'bed_mesh': None, 'configfile':['settings']})['status']
    proof = measured_mesh.verify_adaptive(result['bed_mesh'], result['configfile']['settings']['bed_mesh'],
                                          [140,140], [172,152], before['profiles']['default'])
    print(measured_mesh.ADAPTIVE_MARKER + json.dumps(proof, sort_keys=True), flush=True)
    finish_print()
    return


def standard_or_multicfs_print(cfs, units, scenario):
    # Genuine cold full-grid rows can supply calibration to later clean
    # fault boots. Capture actual guest status, not the world geometry.
    measured = scenario == 'standard' and Path('/genuine-controller').is_file()
    before = rpc('objects/query', objects={'bed_mesh': None})['status']['bed_mesh'] if measured else None
    start(cfs, units)
    active = wait_active()
    verify_print_ready(active, full=True)
    if measured:
        result = rpc('objects/query', objects={'bed_mesh': None, 'configfile': ['settings']})['status']
        profile = measured_mesh.capture(before, result['bed_mesh'], result['configfile']['settings']['bed_mesh'])
        print(measured_mesh.MARKER + json.dumps(profile, sort_keys=True), flush=True)
    if scenario == 'smoke':
        require(active['bed_mesh']['probed_matrix'] == smoke.points(),
                'Expected the saved default mesh')
        print('K2 STEP saved mesh reused')
    finish_print()
    if scenario == 'multicfs-second-print':
        # First print uses the historical three physical units. The
        # second maps tools to logical slots 4 and 5 (unit two A/B).
        selected = {0: 4, 1: 5}
        before = topology.discover(units, snapshot()['box'])
        historical = topology.discover(units, snapshot()['box'], selected=selected)
        require(before['addresses'] == historical['addresses'],
                'CFS identity changed before second print')
        start(True, units, selected=selected)
        verify_print_ready(wait_active())
        finish_print()
        after = topology.discover(units, snapshot()['box'], selected=selected)
        require(after == historical, 'CFS identity changed during second print')
        print(MULTICFS_MARKER + json.dumps(dict(case='second-print', units=units,
              first=before, second=historical, completed=2,
              scope='stock-traffic-no-forced-overflow'), sort_keys=True), flush=True)
    return


def lifecycle_print(cfs, model, units, scenario):
    cancel_during_warmup(cfs, units)
    start(cfs, units)
    warmup()
    # The requests can be serialized until the real 121-point contact mesh
    # and production heat-up end. Only this preparation batch needs the
    # longer guest-time budget; the outer host job limit remains unchanged.
    guards(cfs, model, 'preparing guards', units=units, timeout=1200)
    active = wait_active()
    verify_print_ready(active, full=True)
    print('K2 STEP same file restarted')
    guards(cfs, model, 'active guards', units=units)
    if scenario == 'runout-active-cancel':
        paused = external_runout()
        guards(cfs, model, 'paused guards', paused=True, units=units)
        external_refill()
        resume(paused)
        cancel('active cancel')
        start(cfs, units)
        verify_print_ready(wait_active())
        print('K2 STEP restarted after active cancel')
    elif scenario == 'paused-cancel':
        pause()
        guards(cfs, model, 'paused guards', paused=True, units=units)
        cancel('paused cancel')
        start(cfs, units)
        verify_print_ready(wait_active())
        print('K2 STEP restarted after paused cancel')
        paused = pause()
        resume(paused)
    else:
        if cfs:
            wait_for('production tool change', lambda s: same_file(s)
                     and (s['box']['operation'] or {}).get('kind') == 'change'
                     and (s['box']['operation'] or {}).get('state') == 'running')
            guards(cfs, model, 'tool-change guards', units=units)
        paused = pause()
        guards(cfs, model, 'paused guards', paused=True, units=units)
        resume(paused)
    finish_print()



def exercise(model, case, scenario='standard', units=0):
    units = int(units)
    startup(case, units, scenario if scenario.startswith('multicfs-') else None)
    if case in ('zero', 'small'):
        return
    cfs = case == 'cfs'
    fixture = Path(__file__).with_name('fixtures') / f'{model}-{case}.gcode'
    destination = Path('gcodes') / FILE
    if scenario == refill_case.SCENARIO:
        source_refill(model, units, destination)
        return
    if scenario == 'adaptive-diagnostic':
        adaptive_diagnostic_print(cfs, units, destination)
        return
    if scenario == 'smoke':
        destination.write_text(smoke.print_file(cfs))
    else:
        shutil.copyfile(fixture, destination)
    if scenario in ('standard', 'smoke', 'multicfs-second-print', 'multicfs-startup-link-reclaim'):
        standard_or_multicfs_print(cfs, units, scenario)
        return
    lifecycle_print(cfs, model, units, scenario)

if __name__ == '__main__':
    try:
        exercise(*sys.argv[1:])
    except Exception:
        if Path('last.json').is_file():
            print('K2 LAST STATE', Path('last.json').read_text())
        raise
