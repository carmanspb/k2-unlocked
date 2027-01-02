"""Require evidence from the selected engine and summarize every planned profile."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import box
import bus_faults
import controller_evidence
import measured_mesh
import nightly_coverage
import nightly_groups
import refill_case
from profiles import IMAGES, PANELS, scenario, unit_count, emulation_mode
import topology
from guest_runtime import BUS, CLIENT

CFS_TRACE = [0, 1, 0, 2, 0, 1, 0, 2]
VERSIONS = {'config', 'klipper', 'kernel_release', 'firmware_version', 'zip_sha256'}


def read(path):
    return path.read_text(errors='replace') if path.is_file() else ''


def versions():
    package_db = read(Path('upper/lib/apk/db/installed'))
    versions = dict(re.findall(r'^P:k2-unlocked-(klipper|config)\nV:(\S+)', package_db, re.M))
    manifest = json.loads(read(Path('manifest.json')) or '{}')
    for name in ('kernel_release', 'firmware_version', 'zip_sha256'):
        if name in manifest:
            versions[name] = manifest[name]
    return versions


def topology_record(row, output):
    count = unit_count(row)
    if not count:
        return {}
    records = re.findall(r'^K2 TOPOLOGY (.+)$', output, re.M)
    if row.get('fault') == 'standby-daemon-restart':
        if len(records) != 2 or records[0] != records[1]:
            return {}
    elif len(records) != 1:
        return {}
    try:
        record = json.loads(records[0])
        return record if record == topology.evidence(count, record['addresses']) else {}
    except (ValueError, KeyError, TypeError):
        return {}


def multicfs_receipt(row, output, actions=''):
    if not row.get('multicfs'):
        return {}
    try:
        records = re.findall(r'^K2 MULTICFS (.+)$', output, re.M)
        if len(records) != 1:
            return {}
        receipt = json.loads(records[0])
        if not valid_multicfs(row, receipt, topology_record(row, output)):
            return {}
        if row['multicfs'] == 'startup-link-reclaim':
            index = receipt['physical']
            expected = [f'cfs-link-{state}-{index} box-qmp{index} cfs1={state} ack'
                        for state in ('off', 'on')]
            if actions.splitlines() != expected:
                return {}
        return receipt
    except (ValueError, TypeError, KeyError):
        return {}


def valid_multicfs(row, receipt, record):
    try:
        if row['multicfs'] == 'second-print':
            expected = dict(case='second-print', units=3, first=record,
                            second=topology.evidence(3, record['addresses'], {0: 4, 1: 5}),
                            completed=2, scope='stock-traffic-no-forced-overflow')
        elif row['multicfs'] == 'startup-link-reclaim':
            addresses = record['addresses']
            physical = next(i + 1 for i in range(4) if topology.unit_uid(i) == addresses['4'])
            expected = dict(case='startup-link-reclaim', units=4, addresses=addresses,
                            recovered=addresses, physical=physical, offline=4,
                            online_during=[1, 2, 3], rejected=True, no_job=True, same_uid=True,
                            scope='uart-link-only')
        else:
            return False
        return receipt == expected
    except (ValueError, TypeError, KeyError, StopIteration):
        return False


def valid_trace(row, record, trace, multicfs=None):
    if row.get('fault') == 'startup-owner-loss':
        return (not record and trace.get('slots') in ([], [0])
                and trace.get('strokes') == 0 and trace.get('feed_timeouts') == 0)
    if not unit_count(row):
        return True
    try:
        expected = topology.evidence(unit_count(row), record['addresses'])
        if record != expected:
            return False
        if row.get('refill'):
            # Dedicated source-refill fixture deliberately never reuses T0
            # after its profile changes. The head must clear A before B.
            return trace.get('slots') == expected['trace'][:4]
        if row.get('multicfs'):
            if not valid_multicfs(row, multicfs, record):
                return False
            expected_trace = expected['trace']
            if row['multicfs'] == 'second-print':
                expected_trace += multicfs['second']['trace']
            return trace.get('slots') == expected_trace
        if row.get('fault'):
            _, phase, outcome = bus_faults.CASES[row['fault']]
            if outcome != 'complete':
                slots = trace.get('slots', [])
                return (slots == expected['trace'][:len(slots)]
                        and (phase == 'standby' or len(slots) >= 2))
            if phase == 'standby' and row['fault'] != 'standby-daemon-restart':
                return trace.get('slots') == expected['trace'] * 2
        return trace.get('slots') == expected['trace']
    except (ValueError, KeyError, TypeError):
        return False


def verify_early_admission(row, output, missing):
    if row.get('genuine') and unit_count(row) > 1:
        records = re.findall(r'^K2 CFS EARLY ADMISSION (.+)$', output, re.M)
        try:
            proof = json.loads(records[0]) if len(records) == 1 else {}
            units = unit_count(row)
            valid = proof == dict(units=units, online=list(range(1, units+1)), phase='initializing',
                                  rejected=True, no_job=True, operation_unchanged=True)
        except ValueError:
            valid = False
        if not valid:
            missing.append('genuine multi-unit initializing admission rejection')


def verify(row, output, version):
    required = ["Loaded MCU 'mcu'", "Loaded MCU 'nozzle_mcu'"]
    if row['engine'] == 'guest':
        model = row['model'].replace('K2', 'K2 ')
        required += [f'Machine model: Creality {model}', 'K2 GUEST ' + version['kernel_release'],
                     'K2 EXIT 0', 'k2-panel-enabled=' + PANELS[row['model']]]
    if row['case'] == 'zero':
        required.append('K2 STEP rejected zero')
    else:
        required.append('K2 STEP motors ready')
    if row['case'] == 'solo':
        required.append('K2 STEP no CFS cold discovery')
    if row['case'] in ('solo', 'cfs'):
        checkpoints = ['production homed and meshed', 'production complete']
        selected = scenario(row)
        if selected == 'smoke':
            checkpoints.append('saved mesh reused')
        elif selected == 'adaptive-diagnostic':
            proofs = re.findall(r'^' + re.escape(measured_mesh.ADAPTIVE_MARKER) + r'(.+)$', output, re.M)
            try:
                if len(proofs) != 1 or not measured_mesh.valid_adaptive_proof(json.loads(proofs[0])):
                    checkpoints.append('valid measured adaptive diagnostic proof missing')
            except ValueError:
                checkpoints.append('valid measured adaptive diagnostic proof missing')
        elif selected == refill_case.SCENARIO:
            checkpoints += ['paused by webhooks', 'resumed motion']
        elif selected != 'standard' and not row.get('multicfs'):
            checkpoints += ['repeat production warmup cancel', 'preparing guards',
                            'same file restarted', 'active guards', 'paused guards',
                            'resumed motion']
        if selected == 'runout-active-cancel':
            checkpoints += ['external sensor runout paused', 'external sensor replenished',
                            'active cancel', 'restarted after active cancel']
        elif selected == 'paused-cancel':
            checkpoints += ['paused by webhooks', 'paused cancel', 'restarted after paused cancel']
        elif selected == 'cfs-lifecycle':
            checkpoints += ['tool-change guards', 'paused by webhooks']
        required.extend('K2 STEP ' + name for name in checkpoints)
    missing = [marker for marker in required if marker not in output]
    if unit_count(row) and not topology_record(row, output):
        missing.append('valid cold CFS topology evidence')
    verify_early_admission(row, output, missing)
    if row['engine'] == 'guest' and 'Kernel panic' in output:
        missing.append('kernel panic')
    return missing


def hardware_bus_record(output, bus_log):
    if 'K2 STEP hardware bus ready' not in output:
        return {}
    match = re.search(r'^k2-bus event=transport_ready\b[^\n]*'
                      r'\bbuild=([0-9a-f]{40}) abi=([1-9][0-9]*)\b', bus_log, re.M)
    return dict(build=match[1], abi=int(match[2])) if match else {}


def verify_stimulus(fault, kind, phase, output, result, actor, missing, genuine=False):
    before = result.get('before', {})
    receiver = []
    if phase in ('active', 'change'):
        pre_arm = output.partition(bus_faults.MARKER + fault)[0]
        mesh_marker = measured_mesh.ADAPTIVE_MARKER if genuine else 'K2 STEP saved mesh reused'
        if any(marker not in pre_arm for marker in
               ('K2 STEP production homed and meshed', mesh_marker)):
            missing.append('verified actual print preparation before fault')
    if kind in ('crash', 'hang', 'restart'):
        if not before.get('connected') or not before.get('motor_ready'):
            missing.append('healthy pre-fault service')
        if before.get('printing') != (phase == 'active'):
            missing.append('verified daemon fault phase')
        if kind in ('crash', 'hang'):
            signal_name = 'SIGKILL' if kind == 'crash' else 'SIGSTOP'
            if 'K2 FAULT SIGNAL ' + signal_name not in output:
                missing.append('actual guest daemon signal')
    elif kind in ('gpio', 'jam'):
        if not any(item.get('event') == 'qmp-ack' for item in actor):
            missing.append('observed modeled physical intervention')
        if kind == 'gpio' and not any(item.get('event') == 'gpio-wire-verified' for item in actor):
            missing.append('GPIO original CFS lease without overlapping motor verification')
    elif kind in bus_faults.MOTOR_FAULTS:
        if not motor_stimulus_verified(kind, actor):
            missing.append('genuine motor endpoint and receiver-corroborated stimulus')
    else:
        receiver = [item for item in actor if item.get('event') == 'receiver-verified']
        if len(receiver) != 1 or not receiver[0].get('request'):
            missing.append('receiver-certified injection inside original lease')
        elif kind == 'storm':
            continued = receiver[0].get('continued_storm', {})
            if continued.get('count', 0) < 2 or continued.get('span_s', 0) < .05:
                missing.append('receiver-certified sustained storm after early rejection')
    return receiver


def motor_stimulus_verified(kind, actor):
    endpoint = [item for item in actor if item.get('event') == 'motor-endpoint-response']
    receiver = [item for item in actor if item.get('event') == 'motor-receiver-verified']
    if len(endpoint) != 1 or len(receiver) != 1:
        return False
    try:
        observed, verified = endpoint[0], receiver[0]
        request, response = (bytes.fromhex(observed[k]) for k in ('request', 'response'))
        copies = {'motor-timeout': 0, 'motor-duplicate': 2, 'motor-late': 1}[kind]
        late = [record for record in actor if record.get('event') == 'late-after-expiry']
        return (bus_faults.motor_request(request, 0x84) and
                bus_faults.healthy_motor_reply(response, 0x84)
                and all(verified[k] == observed[k] for k in ('request', 'response', 'action'))
                and observed['action'] == kind and len(verified['receiver_replies']) == copies
                and all(data == response.hex() and when >= verified['request_time']
                        for when, data in verified['receiver_replies'])
                and (kind != 'motor-late' or (len(late) == 1 and late[0]['response'] == observed['response']
                     and observed['host_mono_ns'] < late[0]['host_mono_ns'] < verified['host_mono_ns'])))
    except (ValueError, TypeError, KeyError):
        return False


def verify_original_recovery(kind, output, result, receiver, missing):
    proof = result.get('recovery', {})
    mode = {'trailing-crc': 2, 'chatter': 4, 'proxy': 1}[kind]
    log = output.partition('K2 BUS LOG\n')[2].partition('K2 LOG\n')[0]
    actual = bus_faults.recovery(log, proof.get('address'), proof.get('function'), mode)
    if proof.get('status') != 0 or actual != proof:
        missing.append('unique verified original lease recovery')
    elif len(receiver) == 1:
        try:
            request = bytes.fromhex(receiver[0]['request'])
            if ((request[1], request[4]) != (proof['address'], proof['function'])
                    or len(receiver[0]['original_matches']) != 1):
                raise ValueError('Unrelated request')
        except (ValueError, TypeError, KeyError, IndexError):
            missing.append('original response and recovery refer to same wire operation')


def verify_standby_continuation(result, receiver, missing):
    if len(receiver) != 1:
        return
    record = receiver[0]
    keys = ('request', 'request_time', 'injected_time', 'original_matches',
            'stimulus_count', 'stimulus_span_s', 'next_tx')
    try:
        original = {key: record[key] for key in keys}
        fresh = record['fresh_protection']
        request = bytes.fromhex(original['request'])
        when, reply = original['original_matches'][0]
        valid = (len(original['original_matches']) == 1
                 and bus_faults.motor_request(request, request[1])
                 and when <= original['injected_time']
                 and bus_faults.healthy_motor_reply(bytes.fromhex(reply), request[1])
                 and original['stimulus_count'] >= 2 and original['stimulus_span_s'] >= .05
                 and original['next_tx'] not in (None, original['request'])
                 and fresh['request_time'] > original['injected_time'] + original['stimulus_span_s']
                 and fresh['reply_time'] >= fresh['request_time']
                 and bus_faults.healthy_motor_reply(bytes.fromhex(fresh['reply']), request[1])
                 and fresh['next_tx'] not in (None, original['request']))
        proof = dict(original=original, fresh_protection=fresh)
        token = bus_faults.standby_token(proof)
        if not valid or record['standby_ack'] != token or result.get('standby_ack') != token:
            raise ValueError('Missing matched receiver confirmation')
    except (ValueError, TypeError, KeyError, IndexError):
        missing.append('verified standby pulse and fresh protection without replay')
    if not bus_faults.standby_continued(result.get('standby_before', {}),
                                       result.get('standby_after', {})):
        missing.append('same healthy standby generation with advancing completions')


def verify_completed_fault(fault, kind, phase, output, result, receiver, missing, genuine=False):
    state = result.get('state', {})
    if kind == 'restart':
        before, restarted = result.get('before', {}), result.get('after_restart', {})
        if (not restarted.get('connected') or not restarted.get('motor_ready')
                or restarted.get('instance') == before.get('instance')
                or 'K2 STEP explicit paired service restart' not in output):
            missing.append('fresh verified daemon instance after explicit standby restart')
    elif fault == 'standby-mdly':
        verify_standby_continuation(result, receiver, missing)
    else:
        verify_original_recovery(kind, output, result, receiver, missing)
    if state.get('printer') != 'ready' or not state.get('connected'):
        missing.append('printer and Hardware Bus readiness')
    if not state.get('motor_ready') or state.get('print_state') != 'complete':
        missing.append('same print completed after recovery')
    prints = 2 if phase == 'standby' and kind != 'restart' else 1
    if output.count('K2 STEP production complete') != prints:
        missing.append('actual completed print count')
    mesh_marker = measured_mesh.ADAPTIVE_MARKER if genuine else 'K2 STEP saved mesh reused'
    if any(marker not in output for marker in
           ('K2 STEP production homed and meshed', mesh_marker)):
        missing.append('production print preparation evidence')
    if fault == 'active-chatter' and not any(
            'Side RFID reader:' in line for line in result.get('rfid_outputs', [])):
        missing.append('explicit optional RFID outcome')


def verify_mcu_emergency(actor, require_injection_scope=False):
    records = [item for item in actor if item.get('event') == 'mcu-emergency-verified']
    return (len(records) == 2 and {item.get('mcu') for item in records} == {'mcu', 'nozzle_mcu'}
            and all(item.get('commands', 0) > 0 and item.get('shutdown_responses', 0) > 0
                    and item.get('single_identify') is True and item.get('motion_before_emergency') is True
                    and item.get('scope') in ('whole_run', 'post_injection')
                    and (not require_injection_scope or item.get('scope') == 'post_injection')
                    and re.fullmatch(r'[0-9a-f]{64}', str(item.get('dictionary_sha256') or ''))
                    for item in records))


def verify_shutdown_fault(kind, phase, output, result, actor, missing):
    state = result.get('state', {})
    if state.get('printer') != 'shutdown' or state.get('motor_ready') or state.get('printing'):
        missing.append('protective shutdown revoked motion/print authority')
    cause = {'crash': 'motor bus disconnected', 'hang': 'motor bus disconnected',
             'storm': 'unverified protection', 'gpio': 'lease_conflict'}.get(kind)
    if kind in bus_faults.MOTOR_FAULTS:
        cause = 'unverified protection'
    if cause not in str(result.get('reason') or '').lower():
        missing.append('typed actionable shutdown cause')
    if kind in ('storm', 'gpio'):
        log = output.partition('K2 BUS LOG\n')[2].partition('K2 LOG\n')[0]
        parser = bus_faults.storm_fault if kind == 'storm' else bus_faults.gpio_fault
        if not parser(log):
            missing.append('attributable native protective fault')
    if kind in bus_faults.MOTOR_FAULTS:
        log = output.partition('K2 BUS LOG\n')[2].partition('K2 LOG\n')[0]
        if not bus_faults.motor_terminal(log, 0x84, kind):
            missing.append('typed native motor lease timeout/ambiguity')
        if kind == 'motor-late' and not result.get('late_verified'):
            missing.append('late genuine reply cannot restore revoked authority')
    if phase != 'standby':
        if not verify_mcu_emergency(actor, require_injection_scope=kind in ('storm', 'gpio', *bus_faults.MOTOR_FAULTS)):
            missing.append('actual command and shutdown response from each standard MCU')
        observed = result.get('shutdown_observation_s')
        if type(observed) not in (int, float) or not 0 <= observed <= 5:
            missing.append('bounded observation of revoked authority and serial ACK drain')


def startup_result_verified(row, result, evidence):
    try:
        before = result['before']
        proof = evidence['receiver']
        raw = bytes.fromhex(proof['request'])
        response = bytes.fromhex(proof['response'])
        # Validate the typed ACK and final receiver window which were
        # independently obtained by the wire actor, not by guest assertions.
        if not bus_faults.startup_a2_pair(raw, response):
            return False
        if not (type(proof['request_offset']) is int and type(proof['held_offset']) is int
                and 0 <= proof['request_offset'] < proof['held_offset']
                and isinstance(proof['request_time'], (int, float)) and proof['request_time'] >= 0):
            return False
        terminal = result['terminal']
        return (row.get('genuine') is True and row.get('fault') == 'startup-owner-loss'
                and result.get('case') == 'startup-owner-loss'
                and result.get('outcome') == 'owner-revoked'
                and before.get('motor_ready') is False and before.get('printing') is False
                and before.get('connected') is True and before.get('startup') == 'discovering'
                and type(before.get('generation')) is int and before['generation'] > 0
                and type(result['owner_pid']) is int and result['owner_pid'] > 0
                and result['owner_exit'] == -9 and type(result['daemon_exit']) is int
                and result['daemon_exit'] > 0 and result['socket_closed'] is True
                and 0 <= result['elapsed_s'] <= 10
                and proof['receiver_replies'] == [] and proof['subsequent_tx'] == []
                and result['token'] == bus_faults.startup_owner_loss_token(proof)
                and evidence['stock_endpoint'] == 'box1'
                and evidence['stock_sha256'] == box.CFS[row['box']][1]
                and terminal['reason'] == '6' and terminal['address'] == '1'
                and terminal['fn'] == '162' and int(terminal['epoch']) > 0
                and int(terminal['job']) > 0)
    except (ValueError, TypeError, KeyError):
        return False


def verify_startup_owner(row, output, result, actor, missing):
    # No ordinary ready, motion, mesh, or topology marker may exist.
    if any(marker in output for marker in ('K2 STEP motors ready',
                'K2 STEP production homed and meshed', 'K2 STEP saved mesh reused',
                'K2 STEP production complete', 'K2 TOPOLOGY ', measured_mesh.ADAPTIVE_MARKER)):
        missing.append('startup-only owner loss before readiness/motion')
    held = [entry for entry in actor if entry.get('event') == 'stock-cfs-response-held']
    ack = [entry for entry in actor if entry.get('event') == 'startup-receiver-ack']
    final = [entry for entry in actor if entry.get('event') == 'startup-receiver-final']
    before = re.findall(r'^K2 FAULT STARTUP BEFORE (.+)$', output, re.M)
    try:
        if len(held) != 1 or len(ack) != 1 or len(final) != 1 or len(before) != 1:
            raise ValueError('missing unique evidence')
        if json.loads(before[0]) != result['before']:
            raise ValueError('changed pre-kill state')
        proof = {k: v for k, v in final[0].items() if k not in ('event', 'host_mono_ns', 'token')}
        if proof != {k: v for k, v in ack[0].items() if k not in ('event', 'host_mono_ns', 'token')}:
            raise ValueError('changed receiver window')
        if not (held[0]['host_mono_ns'] <= ack[0]['host_mono_ns'] <= final[0]['host_mono_ns']
                and held[0]['request'] == proof['request'] and held[0]['response'] == proof['response']
                and ack[0]['token'] == final[0]['token'] == result['token']):
            raise ValueError('uncorrelated actor')
        terminal = bus_faults.startup_owner_terminal(output.partition('K2 BUS LOG\n')[2].partition('K2 LOG\n')[0])
        if not terminal or terminal != result['terminal']:
            raise ValueError('missing native owner-loss reason')
        evidence = dict(receiver=proof, stock_endpoint=held[0]['endpoint'],
                        stock_sha256=held[0]['sha256'])
        if not startup_result_verified(row, result, evidence):
            raise ValueError('invalid startup outcome')
        result['startup_scope'] = evidence
    except (ValueError, TypeError, KeyError):
        missing.append('genuine held A2, owner PID loss, native terminal and zero later TX')


def verify_fault(row, output, version, actor):
    fault = row['fault']
    kind, phase, expected = bus_faults.CASES[fault]
    required = ["Loaded MCU 'mcu'", "Loaded MCU 'nozzle_mcu'",
                'Machine model: Creality ' + row['model'].replace('K2', 'K2 '),
                'K2 GUEST ' + version['kernel_release'], 'K2 EXIT 0',
                'k2-panel-enabled=' + PANELS[row['model']],
                'K2 STEP hardware bus ready', bus_faults.MARKER + fault]
    if kind != 'owner-loss':
        required.append('K2 STEP motors ready')
    missing = [marker for marker in required if marker not in output]
    matches = re.findall(r'^K2 FAULT RESULT (.+)$', output, re.M)
    try:
        result = json.loads(matches[0]) if len(matches) == 1 else {}
    except ValueError:
        result = {}
    if result.get('case') != fault or result.get('outcome') != expected:
        missing.append('expected typed fault outcome')
        return missing, result
    if kind == 'owner-loss':
        verify_startup_owner(row, output, result, actor, missing)
        if 'Kernel panic' in output:
            missing.append('kernel panic')
        return missing, result
    if row.get('genuine') and fault not in ('standby-daemon-crash', 'standby-daemon-hang'):
        proofs = re.findall(r'^' + re.escape(measured_mesh.ADAPTIVE_MARKER) + r'(.+)$', output, re.M)
        expected_meshes = 2 if phase == 'standby' and kind != 'restart' else 1
        try:
            valid_meshes = len(proofs) == expected_meshes and all(
                measured_mesh.valid_adaptive_proof(json.loads(proof)) for proof in proofs)
        except (ValueError, TypeError):
            valid_meshes = False
        if not valid_meshes:
            missing.append('actual measured adaptive footprint mesh evidence')
    receiver = verify_stimulus(fault, kind, phase, output, result, actor, missing, genuine=bool(row.get('genuine')))
    state = result.get('state', {})
    if expected == 'complete':
        verify_completed_fault(fault, kind, phase, output, result, receiver, missing, genuine=bool(row.get('genuine')))
    elif expected == 'shutdown':
        verify_shutdown_fault(kind, phase, output, result, actor, missing)
    elif (state.get('printer') != 'ready' or not state.get('motor_ready')
          or not state.get('paused') or not bus_faults.jam_recovery(state)):
        missing.append('actionable filament pause without unrelated shutdown')
    if 'Kernel panic' in output:
        missing.append('kernel panic')
    return missing, result


def measured_receipt_record(row, output):
    """Return scoped mesh provenance, not just a print's green verdict."""
    if not row.get('genuine'):
        return {}
    path = os.environ.get('SCRIBBLER_MEASURED_MESH_RECEIPT')
    producer = row['id'] in nightly_groups.PRODUCERS.values()
    if producer:
        path = 'measured-mesh-receipt.json'
    if not path:
        return {}
    try:
        receipt = json.loads(Path(path).read_text())
        if receipt['scope'] != 'measured-contact-mesh-only' or receipt['probe_count'] != 121:
            return {}
        proofs = [json.loads(raw) for raw in re.findall(r'^' + re.escape(measured_mesh.ADAPTIVE_MARKER) + r'(.+)$', output, re.M)]
        bounds = (refill_case.LOWER, refill_case.UPPER) if row.get('refill') else ()
        if (row.get('refill') and len(proofs) != 1
                or any(not measured_mesh.valid_adaptive_proof(proof, *bounds) for proof in proofs)):
            return {}
        return dict(fingerprint=receipt['fingerprint'], serial_sha256=receipt['serial_sha256'],
                    profile_sha256=hashlib.sha256(measured_mesh.profile_text(receipt['profile']).encode()).hexdigest(),
                    role='producer' if producer else 'adaptive', proofs=proofs)
    except (OSError, TypeError, ValueError, KeyError):
        return {}


def record_hardware_bus(row, output, missing):
    hardware_bus = {}
    if row['engine'] == 'guest' and (Path('root') / CLIENT).is_file():
        bus_log = output.partition('K2 BUS LOG\n')[2].partition('K2 LOG\n')[0]
        Path('hardware-bus.log').write_text(bus_log)
        hardware_bus = hardware_bus_record(output, bus_log)
        if not hardware_bus:
            missing.append('packaged Hardware Bus readiness and persistent log')
        else:
            with (Path('root') / BUS).open('rb') as binary:
                hardware_bus['sha256'] = hashlib.file_digest(binary, 'sha256').hexdigest()
    return hardware_bus


def record_scenario_details(row, output, missing):
    trace = box.evidence() if row['box'] else {}
    discovered = topology_record(row, output)
    multicfs = multicfs_receipt(row, output, read(Path('actions.log')))
    if row.get('multicfs') and not multicfs:
        missing.append('exact genuine multi-CFS scenario and control evidence')
    refill = {}
    if row.get('refill'):
        wire = Path('wire.log')
        refill = refill_case.receipt(output, read(Path('refill-actor.log')),
                                     wire.read_bytes().decode('latin1') if wire.is_file() else '',
                                     commands=read(Path('commands.log')),
                                     descriptor=read(Path('unit1')), boards=read(Path('boards')))
        if not refill or not Path('boards').is_file():
            missing.append('genuine source-refill physical overlap, stock UART and production metadata/purge evidence')
    if not valid_trace(row, discovered, trace, multicfs):
        missing.append('expected physical toolhead transitions for discovered CFS mapping')
    return trace, discovered, multicfs, refill


def record(row):
    output = read(Path('serial.log'))
    if row['engine'] == 'host':
        output += read(Path('klippy.log'))
    else:
        Path('klippy.log').write_text(output.partition('K2 LOG\n')[2])
    version = versions()
    fault_result = {}
    if set(version) != VERSIONS:
        missing = ['package metadata']
    elif row.get('fault'):
        try:
            actor = json.loads(read(Path('fault-actor.json')) or '[]')
        except ValueError:
            actor = []
        missing, fault_result = verify_fault(row, output, version, actor)
    else:
        missing = verify(row, output, version)
    hardware_bus = record_hardware_bus(row, output, missing)
    steps = re.findall(r'^K2 STEP (.+)$', output, re.M)
    trace, discovered, multicfs, refill = record_scenario_details(row, output, missing)
    emulator = read(Path('scribbler-revision.txt')).strip()
    if row.get('genuine') and not re.fullmatch('[0-9a-f]{40}', emulator):
        missing.append('exact Scribbler source revision')
    controllers = controller_evidence.read(row)
    if row.get('genuine') and not controllers:
        missing.append('verified independent stock controller wire evidence without model fallback')
    mesh = measured_receipt_record(row, output)
    if row.get('genuine') and (row['id'] in nightly_groups.PRODUCERS.values() or
            (row.get('fault') and row['fault'] not in nightly_groups.NO_MESH_FAULTS)
            or row.get('adaptive_diagnostic') or row.get('refill')):
        if not mesh:
            missing.append('verified measured calibration provenance')
    passed = not missing and os.environ.get('OUTCOME') == 'success'
    images = [IMAGES[row[key]] for key in ('main', 'nozzle')]
    if row['box']:
        images.append(box.CFS[row['box']])
    result = dict(row, emulation_mode=emulation_mode(row), topology=discovered, trace=trace, versions=version, steps=steps, missing=missing, passed=passed,
                  hardware_bus=hardware_bus, fault_result=fault_result, stock_controllers=controllers, measured_mesh=mesh,
                  scribbler_revision=emulator,
                  panel=PANELS[row['model']] if row['engine'] == 'guest' else None,
                  images=images)
    if row.get('multicfs'):
        result['multicfs_receipt'] = multicfs
    if row.get('refill'):
        result['refill_receipt'] = refill
    Path(row['id'] + '.json').write_text(json.dumps(result, indent=2))
    if not passed:
        raise SystemExit(f"Failed after {steps}, missing evidence {missing}")


def row_test_label(row):
    labels = {'solo': 'External spool', 'small': 'Small offset accepted',
              'zero': 'Zero offset rejected', 'cfs': 'Simulated CFS'}
    test = f'CFS {row["box"]} ×{unit_count(row)}' if row['box'] else labels[row['case']]
    if row.get('fault'):
        test += ' · ' + row['fault']
    elif row.get('smoke'):
        test += ' · short print with saved mesh'
    elif row.get('lifecycle') or row.get('multicfs') or row.get('refill'):
        test += ' · ' + scenario(row)
    test += ' · ' + emulation_mode(row)
    if row.get('genuine'):
        test += ' · stock main 023 / E ' + row.get('extruder_variant', '023')
    return test


def summarize_row(row, directory):
    try:
        result = json.loads(read(directory / (row['id'] + '.json')) or '{}')
    except json.JSONDecodeError:
        result = {'missing': ['Invalid job report']}
    version = result.get('versions', {})
    bus = result.get('hardware_bus') or {}
    trace = result.get('trace') or {}
    valid = (result.get('passed') is True and set(version) == VERSIONS
             and all(result.get(k) == v for k, v in row.items())
             and result.get('emulation_mode') == emulation_mode(row)
             and valid_trace(row, result.get('topology') or {}, trace, result.get('multicfs_receipt'))
             and controller_evidence.verified(row, result.get('stock_controllers') or {}))
    if row.get('genuine'):
        emulator = result.get('scribbler_revision', '')
        expected = os.environ.get('SCRIBBLER_SHA')
        valid = valid and isinstance(emulator, str) and bool(re.fullmatch('[0-9a-f]{40}', emulator)) and (
            not expected or emulator == expected)
    if row.get('refill'):
        valid = valid and bool(bus) and refill_case.valid_receipt(result.get('refill_receipt', {}))
    if row.get('fault'):
        fault_result = result.get('fault_result') or {}
        valid = (valid and bool(bus) and fault_result.get('case') == row['fault']
                 and fault_result.get('outcome') == bus_faults.CASES[row['fault']][2])
        if row['fault'] == 'startup-owner-loss':
            valid = valid and startup_result_verified(row, fault_result, fault_result.get('startup_scope', {}))
    status = '🟢 Passed' if valid else ('🔴 Failed' if result else '⚪ Missing')
    last = (result.get('steps') or ['No checkpoint'])[-1]
    detail = '—'
    if trace:
        slots = ' → '.join('empty' if n == 0 else f'{(n-1)//4+1}{chr(65+(n-1)%4)}'
                           for n in trace['slots'])
        detail = f"{slots} / {trace['feed_timeouts']} / {trace['strokes']}"
        if valid and not row.get('fault') and (trace['feed_timeouts'] != 0 or not (trace['strokes'] or row.get('refill'))):
            status = '🟡 Passed with caveats'
    main, nozzle = (IMAGES[row[key]][0][:-4].split('_', 1)[1].replace('-mcu0_', '/').replace('-noz0_', '/')
                    for key in ('main', 'nozzle'))
    count_label = {'🟢': 'Passed', '🟡': 'With warnings', '🔴': 'Failed', '⚪': 'Missing'}[status[0]]
    if not valid and result.get('missing'):
        last += ' · Missing ' + ', '.join(result['missing'][:3])
    model = row['model'].replace('K2', 'K2 ')
    test = row_test_label(row)
    line = (f"| {model} | {row['engine']} | `{main}` | `{nozzle}` | "
            f"{test} | {status} | {last} | {detail} |")
    return valid, count_label, line, version, bus


def summary_header(success, counts, versions_seen, nightly):
    verdict = 'Needs attention' if not success else (
        'Passed with warnings' if counts['With warnings'] else 'Passed')
    title = os.environ.get('REPORT_TITLE', 'Klipper validation')
    top = [f'# {title} — {verdict}', '',
           ' · '.join(f'**{label}** {count}' for label, count in counts.items()), '']
    if len(versions_seen) == 1:
        v = dict(next(iter(versions_seen)))
        if set(v) == VERSIONS:
            top.extend([f"Firmware `{v['firmware_version']}` · Kernel `{v['kernel_release']}` · "
                        f"{'Baseline Klipper' if nightly else 'Klipper'} `{v['klipper']}` · Configuration `{v['config']}`", ''])
    if counts['With warnings']:
        top.extend(['The print completed the requested checks. Review feed timeouts and '
                    'unconfirmed cutter movement in the affected rows.', ''])
    return top



def append_historical_coverage(rows, lines):
    if all(row.get('genuine') for row in rows):
        coverage = nightly_coverage.coverage(rows)
        lines.extend(['', '## Historical coverage obligations', '',
                      '| ID | Planned genuine rows | Exact host contract tests (separate lane) | Required remaining evidence |', '|---|---|---|---|'])
        for item in coverage:
            names = ', '.join(item['rows']) or 'No executable row yet'
            host = ', '.join(item['host_tests']) or 'None'
            lines.append(f"| {item['id']} | {names} | {host} | {item['missing'] or 'Planned; see individual verdicts'} |")
        if nightly_coverage.required_gaps(rows):
            lines.append('**Full historical coverage is incomplete; a passing subset is not qualification.**')
            return False
    return True


def summarize(rows, directory):
    counts = {'Passed': 0, 'With warnings': 0, 'Failed': 0, 'Missing': 0}
    nightly = os.environ.get('NIGHTLY')
    emulator = os.environ.get('SCRIBBLER_SHA')
    modes = {emulation_mode(row) for row in rows}
    lines = ['## Hardware combinations', '',
             'Emulation mode: **' + ', '.join(sorted(modes)) + '**.', '',
             f'Klipper source `{nightly}` with the candidate native helper and dependencies. Package versions below describe the baseline.' if nightly else
             'Each row uses the candidate’s Klipper and original main and nozzle applications.',
             'Guest CFS rows run the listed CFS application. Host CFS rows simulate the box.',
             ('Genuine rows require stock motor, belt (where fitted) and side RFID controller wire receipts. '
              'The physical plant and sensors remain modeled; a tool change does not verify physical cutting.'
              if all(row.get('genuine') for row in rows) else
              'Protocol-model rows use modeled motor, belt and side RFID replies and virtual sensors. '
              'They are not genuine-controller qualification. A tool change does not verify physical cutting.'),
             '', '| Model | Engine | Main | Nozzle | Test | Result | Last checkpoint | Toolhead / feed timeouts / strokes |',
             '|---|---|---|---|---|---|---|---|']
    passed = True
    versions_seen = set()
    buses_seen = set()
    for row in rows:
        valid, count_label, line, version, bus = summarize_row(row, directory)
        if version:
            versions_seen.add(tuple(sorted(version.items())))
        if bus:
            buses_seen.add(tuple(sorted(bus.items())))
        passed &= valid
        counts[count_label] += 1
        lines.append(line)
    if emulator:
        lines += ['', f'Scribbler source `{emulator}`']
    if any(row.get('fault') for row in rows):
        lines += ['', '## Pending Hardware Bus coverage (not counted as passes)', '']
        lines.extend('- ' + gap for gap in bus_faults.GAPS)
    if len(versions_seen) > 1:
        lines += ['', '**Inconsistent versions across jobs. Check the per-job verdicts.**']
    for version in sorted(versions_seen):
        lines.append('')
        lines.extend(f'- {key} `{value}`' for key, value in version)
    if len(buses_seen) > 1:
        lines += ['', '**Inconsistent Hardware Bus builds across jobs.**']
    for bus in sorted(buses_seen):
        lines.append('')
        lines.extend(f'- Hardware Bus {key} `{value}`' for key, value in bus)
    passed = append_historical_coverage(rows, lines) and passed
    success = passed and len(versions_seen) == 1 and len(buses_seen) <= 1
    top = summary_header(success, counts, versions_seen, nightly)
    return '\n'.join(top + lines), success

if __name__ == '__main__':
    if sys.argv[1] == 'record':
        record(json.loads(os.environ['ROW']))
    else:
        summary, success = summarize(json.loads(os.environ['ROWS']), Path('reports'))
        Path('scribbler-summary.md').write_text(summary + '\n')
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as stream:
            print(summary, file=stream)
        sys.exit(0 if success else 1)
