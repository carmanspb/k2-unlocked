"""Gate genuine-controller qualification on direct, correlated wire evidence."""
import json
import math
import struct
from pathlib import Path

import bus_faults
import profiles


RECEIPT = 'stock-controllers.json'


def expected_endpoints(row):
    inputs = profiles.controller_inputs(row)
    count = 4 if row['model'] == 'K2Plus' else 2
    endpoints = {('main', 'MOTOR', address): profiles.CONTROLLERS[inputs['MOTOR']][1]
                 for address in range(0x81, 0x81 + count)}
    endpoints['nozzle', 'EXTRUDER', 0x81] = profiles.CONTROLLERS[inputs.get('EXTRUDER', inputs['MOTOR'])][1]
    endpoints['main', 'RFID', 0x11] = profiles.CONTROLLERS[inputs['RFID']][1]
    if 'BELT' in inputs:
        endpoints.update({('main', 'BELT', address): profiles.CONTROLLERS[inputs['BELT']][1]
                          for address in (0x21, 0x22)})
    return endpoints


def expected_clock_slot(record):
    role, address = record['role'], record['address']
    return {'MOTOR': address - 0x81, 'EXTRUDER': 4,
            'BELT': 5 + address - 0x21, 'RFID': 7}[role]


def transaction_verified(record):
    try:
        request, response = (bytes.fromhex(record[key]) for key in ('request', 'response'))
        address = record['address']
        return (bus_faults.valid(request) and bus_faults.valid(response)
                and request[1] == response[1] == address
                and request[4] == response[4] and response[3] == 0
                and request[4] == {'MOTOR': 0x0c, 'EXTRUDER': 0x0c,
                                   'BELT': 0x00, 'RFID': 0x14}[record['role']]
                and record['icount'] == {'MOTOR': 'shift=5,align=on,sleep=on',
                                          'EXTRUDER': ('shift=3,align=on,sleep=on'
                                                       if record['sha256'] == profiles.CONTROLLERS['MOTOR_022'][1]
                                                       else 'shift=5,align=on,sleep=on'),
                                          'BELT': 'shift=6,align=on,sleep=on',
                                          'RFID': 'shift=4,align=on,sleep=on'}[record['role']]
                and type(record['stock_clock_slot']) is int
                and record['stock_clock_slot'] == expected_clock_slot(record)
                and record['process_alive'] is True
                and not record['errors'] and record['transaction_count'] > 0
                and not record['invalid_guest_frames']
                and (record['role'] != 'BELT' or response[5:-1] == bytes.fromhex('01020304'))
                and (record['role'] != 'RFID' or response[5:-1] == b'010' + bytes(24))
                and record.get('origin') in ('guest', 'preflight')
                and record['response_time'] >= record['request_time']
                and (record['role'] not in ('MOTOR', 'EXTRUDER')
                     or (bus_faults.motor_request(request, address)
                         and bus_faults.healthy_motor_reply(response, address))))
    except (ValueError, TypeError, KeyError, IndexError):
        return False


def calibration_read(entry, register, expected):
    """Verify actual guest readback, not a modeled fixture declaration."""
    for tx in entry.get('transactions', []):
        try:
            request, response = (bytes.fromhex(tx[key]) for key in ('request', 'response'))
            if (tx.get('origin') == 'guest' and bus_faults.valid(request) and bus_faults.valid(response)
                    and request[1] == response[1] == entry['address']
                    and request[3:-1] == bytes((0, 6, 2, register))
                    and response[3:5] == b'\x00\x06' and len(response) == 10
                    and (response[5:-1] == struct.pack('<f', expected) if register == 0x09
                         else math.isclose(struct.unpack('<f', response[5:-1])[0],
                                           struct.unpack('<f', struct.pack('<f', expected))[0],
                                           rel_tol=0, abs_tol=1e-6))
                    and tx['response_time'] >= tx['request_time']):
                return True
        except (ValueError, TypeError, KeyError, IndexError):
            continue
    return False


def offsets_verified(row, endpoints):
    if row['case'] == 'zero':
        # The startup guard can reject the first actual invalid motor read
        # before accessing the remaining genuine endpoints.
        return any(entry['role'] == 'MOTOR' and calibration_read(entry, 0x09, 282.4)
                   and calibration_read(entry, 0x19, 0.0) for entry in endpoints)
    motors = [entry for entry in endpoints if entry['role'] in ('MOTOR', 'EXTRUDER')]
    # Use frozen calibration values, allowing the stock degree-register's
    # own documented 1e-6-degree tolerance. Garbage can still be nonzero.
    return all(calibration_read(entry, 0x09, 282.4)
               and calibration_read(entry, 0x19, (
                   .15 if entry['role'] == 'MOTOR' else .06) if row['case'] == 'small' else 3.8)
               for entry in motors)


def consumed_motion_verified(row, evidence):
    keys = ('encoder_forward', 'encoder_reverse', 'timer_rising', 'timer_falling',
            'encoder_source_ns', 'encoder_angle', 'snapshot_deferrals')
    if any(type(evidence.get(key)) is not int or evidence[key] < 0 for key in keys):
        return False
    pairs = (('encoder_forward', 'enabled_forward'), ('encoder_reverse', 'enabled_reverse'),
             ('timer_rising', 'rising'), ('timer_falling', 'falling'))
    if (any(evidence[consumed] > evidence[source] for consumed, source in pairs)
            or evidence['encoder_source_ns'] > evidence['source_virtual_ns']
            or not evidence['encoder_forward'] + evidence['encoder_reverse']):
        return False
    # Match the explicit ideal virtual plant's signed modulo/truncation.
    net = evidence['encoder_forward'] - evidence['encoder_reverse']
    turns = net % 3200 if net >= 0 else -(abs(net) % 3200)
    angle = (1234 + int(turns * 32768 / 3200)) & 0x7fff
    if evidence['encoder_angle'] != angle:
        return False
    # A completed print must consume the complete source motion. Protective
    # faults may cancel the tail safely; do not require unsafe catch-up.
    expected = bus_faults.CASES[row['fault']][2] if row.get('fault') else 'complete'
    return expected != 'complete' or all(evidence[consumed] == evidence[source]
                                          for consumed, source in pairs)


def timeline_verified(row, entry):
    timeline = entry.get('step_timeline', {})
    keys = ('published', 'consumed', 'source_origin_ns', 'horizon_ns',
            'receiver_origin_ns', 'receiver_progress_ns', 'source_common_origin_ns',
            'waits', 'max_wait_host_ns')
    if (timeline.get('abi') != 0x54494D03 or any(timeline.get(k) != 1 for k in ('armed', 'active', 'ready'))
            or any(type(timeline.get(k)) is not int or timeline[k] < 0 for k in keys)):
        return False
    remaining = timeline['published'] - timeline['consumed']
    if (timeline['consumed'] <= 0 or not 0 <= remaining <= 65536
            or any(timeline[k] <= 0 for k in ('source_origin_ns', 'receiver_origin_ns',
                                                  'source_common_origin_ns', 'horizon_ns'))
            or timeline['receiver_progress_ns'] > timeline['horizon_ns']):
        return False
    # A successful end-to-end print must consume every chronological input.
    # A protective failure may deliberately revoke the remaining motion.
    outcome = bus_faults.CASES[row['fault']][2] if row.get('fault') else 'complete'
    return outcome != 'complete' or row['case'] in ('small', 'zero') or remaining == 0


def motion_verified(row, receipt, endpoints):
    if not receipt.get('main_step_external') or not receipt.get('chronological_step_timeline'):
        return False
    no_motion = row['case'] in ('small', 'zero') or row.get('fault') in (
        'standby-daemon-crash', 'standby-daemon-hang')
    motors = [entry for entry in endpoints if entry['role'] in ('MOTOR', 'EXTRUDER')]
    if not no_motion and receipt.get('motion_qualified') is not True:
        return False
    for entry in motors:
        if not timeline_verified(row, entry):
            return False
        evidence = entry.get('motion_evidence', {})
        if no_motion:
            if evidence.get('enabled_forward') != 0 or evidence.get('enabled_reverse') != 0:
                return False
            continue
        keys = ('rising', 'falling', 'enabled_forward', 'enabled_reverse',
                'source_virtual_ns', 'motor_virtual_ns', 'encoder_reads',
                'encoder_changes', 'timer_reads')
        if any(type(evidence.get(key)) is not int or evidence[key] < 0 for key in keys):
            return False
        if (evidence['enabled_forward'] + evidence['enabled_reverse'] <= 0
                or evidence['rising'] < evidence['enabled_forward'] + evidence['enabled_reverse']
                or any(evidence[key] <= 0 for key in ('falling', 'source_virtual_ns',
                        'motor_virtual_ns', 'encoder_reads', 'encoder_changes', 'timer_reads'))
                or not consumed_motion_verified(row, evidence)):
            return False
    return True


WIRE_TIMING_SCOPE = "source-observed virtual T113 to main stock motor UART; no electrical collision fidelity"


def uart_timeline_verified(entry):
    # The source common clock and receiver progress are on the same absolute
    # shared axis. The source epoch is signed (QEMU can have a negative offset).
    evidence = entry.get('uart_timeline', {})
    nonnegative = ('source_origin_ns', 'horizon_ns', 'receiver_origin_ns',
                   'receiver_progress_ns', 'source_last_ns', 'published', 'consumed',
                   'published_bytes', 'delivered_bytes', 'mirrored_bytes', 'idle_events',
                   'overlaps', 'waits', 'max_wait_host_ns', 'late_events',
                   'overflow_events', 'mirror_errors')
    if (evidence.get('abi') != 0x57555201
            or any(type(evidence.get(key)) is not int or evidence[key] != value
                   for key, value in (('active', 1), ('ready', 1), ('relative', 0)))
            or type(evidence.get('source_epoch_ns')) is not int
            or any(type(evidence.get(key)) is not int or evidence[key] < 0
                   for key in nonnegative)):
        return False
    published = evidence['published']
    size = evidence['published_bytes']
    return (published > 0 and published == evidence['consumed']
            and published <= size <= 258 * published
            and size == evidence['delivered_bytes'] == evidence['mirrored_bytes']
            and 0 < evidence['source_origin_ns'] <= evidence['source_last_ns']
            <= evidence['receiver_progress_ns'] <= evidence['horizon_ns']
            and 0 < evidence['idle_events'] <= published
            and evidence['overlaps'] < published
            and not any(evidence[key] for key in
                        ('late_events', 'overflow_events', 'mirror_errors')))


def wire_timing_verified(receipt, endpoints):
    # This timing evidence covers T113 source fanout to main motor UARTs only.
    # Genuine nozzle, belt and RFID participation are separately proven by
    # their actual independent wire/firmware receipts; no collision claim.
    return (receipt.get('wire_timing_qualified') is True
            and receipt.get('wire_timing_scope') == WIRE_TIMING_SCOPE
            and all(uart_timeline_verified(entry) for entry in endpoints
                    if entry['bus'] == 'main' and entry['role'] == 'MOTOR'))


def startup_verified(row, receipt):
    """Identity/no-motion only for the deliberately pre-ready terminal case."""
    try:
        endpoints = receipt['endpoints']
        actual = {(entry['bus'], entry['role'], entry['address']): entry['sha256']
                  for entry in endpoints}
        return (row.get('genuine') is True and row.get('fault') == 'startup-owner-loss'
                and receipt['modeled_responders'] == []
                and receipt.get('nozzle_external') is True
                and receipt.get('shared_clock_aligned') is True
                and receipt.get('main_step_external') is True
                and receipt.get('chronological_step_timeline') is True
                and len(actual) == len(endpoints) and actual == expected_endpoints(row)
                and all(entry['process_alive'] is True and not entry['errors']
                        and entry['invalid_guest_frames'] == 0
                        and entry['stock_clock_slot'] == expected_clock_slot(entry)
                        for entry in endpoints)
                and all(entry['motion_evidence']['enabled_forward'] == 0
                        and entry['motion_evidence']['enabled_reverse'] == 0
                        for entry in endpoints if entry['role'] in ('MOTOR', 'EXTRUDER')))
    except (ValueError, KeyError, TypeError):
        return False


def compact_startup(receipt):
    # Other endpoints are present with exact identity, not qualified as
    # executing their ordinary transactions/printing in this early-stop row.
    endpoints = [{key: entry[key] for key in
                  ('bus', 'role', 'address', 'sha256', 'process_alive', 'errors',
                   'invalid_guest_frames', 'stock_clock_slot')}
                 | {'motion_evidence': entry.get('motion_evidence', {})}
                 for entry in receipt['endpoints']]
    return dict(scope='startup-identity-no-motion-only', endpoints=endpoints,
                modeled_responders=receipt['modeled_responders'],
                nozzle_external=receipt['nozzle_external'],
                shared_clock_aligned=receipt['shared_clock_aligned'],
                main_step_external=receipt['main_step_external'],
                chronological_step_timeline=receipt['chronological_step_timeline'])


def verified(row, receipt):
    if not row.get('genuine'):
        return True
    if row.get('fault') == 'startup-owner-loss':
        return startup_verified(row, receipt)
    try:
        endpoints = receipt['endpoints']
        expected = expected_endpoints(row)
        actual = {(entry['bus'], entry['role'], entry['address']): entry['sha256']
                  for entry in endpoints}
        return (receipt['modeled_responders'] == []
                and receipt.get('nozzle_external') is True
                and receipt.get('shared_clock_aligned') is True
                and wire_timing_verified(receipt, endpoints)
                and motion_verified(row, receipt, endpoints)
                and len(actual) == len(endpoints)
                and actual == expected and all(transaction_verified(entry) for entry in endpoints)
                and all(row['case'] == 'zero' or entry['role'] not in ('MOTOR', 'EXTRUDER')
                        or entry.get('origin') == 'guest' for entry in endpoints)
                and offsets_verified(row, endpoints))
    except (ValueError, TypeError, KeyError):
        return False


def compact(receipt):
    # The job-local evidence keeps the full helper receipt. The cross-job
    # verdict preserves only proof needed to independently revalidate PASS.
    entries = []
    for entry in receipt.get('endpoints', []):
        selected = {key: entry[key] for key in ('bus', 'role', 'address', 'sha256',
                    'process_alive', 'request', 'response', 'origin', 'errors', 'icount', 'stock_clock_slot',
                    'transaction_count', 'invalid_guest_frames', 'request_time', 'response_time')}
        selected['motion_evidence'] = entry.get('motion_evidence', {})
        selected['step_timeline'] = entry.get('step_timeline', {})
        if entry['bus'] == 'main' and entry['role'] == 'MOTOR':
            selected['uart_timeline'] = entry.get('uart_timeline', {})
        selected['transactions'] = [tx for tx in entry.get('transactions', [])
                                    if tx.get('request', '')[8:14] in ('060209', '060219')]
        entries.append(selected)
    return dict(modeled_responders=receipt['modeled_responders'], endpoints=entries,
                nozzle_external=receipt['nozzle_external'],
                shared_clock_aligned=receipt['shared_clock_aligned'],
                chronological_step_timeline=receipt['chronological_step_timeline'],
                main_step_external=receipt['main_step_external'],
                wire_timing_qualified=receipt.get('wire_timing_qualified', False),
                wire_timing_scope=receipt.get('wire_timing_scope'),
                motion_qualified=receipt.get('motion_qualified', False))


def read(row):
    if not row.get('genuine'):
        return {}
    try:
        receipt = json.loads(Path(RECEIPT).read_text())
        if Path('boards').read_text().strip():
            return {}
        printer = json.loads(Path('printer.json').read_text())
        if any(chip.get('behind') for chip in printer['mcus']):
            return {}
        if not verified(row, receipt):
            return {}
        return (compact_startup(receipt) if row.get('fault') == 'startup-owner-loss'
                else compact(receipt))
    except (OSError, ValueError, KeyError, TypeError):
        return {}
