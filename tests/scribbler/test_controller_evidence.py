import json
import struct
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path

import bus_faults
import controller_evidence
import profiles
import report


def frame(address, body):
    packet = bytes([0xf7, address, len(body) + 1]) + body
    return (packet + bytes([bus_faults.crc(packet[2:])])).hex()


class ControllerEvidence(unittest.TestCase):
    def setUp(self):
        self.row = dict(profiles.matrix('K2Plus', 'guest', 'solo')[0], genuine=True)
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(self.directory))

    def calibration(self, entry, register, value):
        address = entry['address']
        return dict(origin='guest', request=frame(address, bytes((0, 6, 2, register))),
                    response=frame(address, bytes.fromhex('0006') + struct.pack('<f', value)),
                    request_time=2, response_time=3)

    def evidence(self, row):
        # Synthetic data only tests the validator, not the firmware qualification.
        expected = controller_evidence.expected_endpoints(row)
        records = []
        for (bus, role, address), digest in expected.items():
            fn = {'MOTOR': 0x0c, 'EXTRUDER': 0x0c, 'BELT': 0x00, 'RFID': 0x14}[role]
            request = frame(address, bytes([0xff if role == 'RFID' else 0, fn, 0x0b]))
            payload = {'BELT': bytes.fromhex('01020304'), 'RFID': b'010' + bytes(24)}.get(role, bytes(8))
            response = frame(address, bytes([0, fn]) + payload)
            shift = {'MOTOR': 5, 'EXTRUDER': 3 if digest == profiles.CONTROLLERS['MOTOR_022'][1] else 5,
                     'BELT': 6, 'RFID': 4}[role]
            records.append(dict(bus=bus, role=role, address=address,
                                icount=f'shift={shift},align=on,sleep=on', sha256=digest,
                                stock_clock_slot=controller_evidence.expected_clock_slot(dict(role=role, address=address)),
                                request=request, response=response,
                                request_time=1.0, response_time=1.1, process_alive=True,
                                origin='guest', transactions=[], transaction_count=1, errors=[], invalid_guest_frames=0))
        for entry in records:
            if entry['bus'] == 'main' and entry['role'] == 'MOTOR':
                entry['uart_timeline'] = dict(abi=0x57555201, active=1, ready=1, relative=0,
                    source_origin_ns=100000, source_epoch_ns=-90000, horizon_ns=120000,
                    receiver_origin_ns=10000, receiver_progress_ns=119000, source_last_ns=118000,
                    published=3, consumed=3, published_bytes=23, delivered_bytes=23,
                    mirrored_bytes=23, idle_events=3, overlaps=0, waits=1,
                    max_wait_host_ns=500, late_events=0, overflow_events=0, mirror_errors=0)
            if entry['role'] in ('MOTOR', 'EXTRUDER'):
                entry['transactions'] = [self.calibration(entry, 0x09, 282.4),
                                         self.calibration(entry, 0x19, 3.8)]
                entry['step_timeline'] = dict(abi=0x54494D03, armed=1, active=1, ready=1,
                    published=20, consumed=20, source_origin_ns=10000, horizon_ns=5000,
                    receiver_origin_ns=12000, receiver_progress_ns=4999, source_common_origin_ns=20000,
                    waits=0, max_wait_host_ns=0)
                entry['motion_evidence'] = dict(rising=10, falling=10, enabled_forward=9,
                    enabled_reverse=1, source_virtual_ns=5000, motor_virtual_ns=6000,
                    encoder_reads=4, encoder_changes=3, timer_reads=3,
                    encoder_forward=9, encoder_reverse=1, timer_rising=10, timer_falling=10,
                    encoder_source_ns=5000, encoder_angle=1315, snapshot_deferrals=0)
        return dict(modeled_responders=[], endpoints=records, nozzle_external=True,
                    main_step_external=True, shared_clock_aligned=True, chronological_step_timeline=True,
                    wire_timing_qualified=True, wire_timing_scope=controller_evidence.WIRE_TIMING_SCOPE,
                    motion_qualified=True)

    def test_startup_scope_never_qualifies_ordinary_motion(self):
        row = dict(self.row, fault='startup-owner-loss')
        receipt = self.evidence(row)
        for item in receipt['endpoints']:
            item.pop('request', None)
            item.pop('response', None)
            item['transaction_count'] = 0
            if item['role'] in ('MOTOR', 'EXTRUDER'):
                item['motion_evidence'] = dict(enabled_forward=0, enabled_reverse=0)
        receipt['motion_qualified'] = False
        receipt['wire_timing_qualified'] = False
        self.assertTrue(controller_evidence.verified(row, receipt))
        self.assertTrue(controller_evidence.verified(row, controller_evidence.compact_startup(receipt)))
        self.assertFalse(controller_evidence.verified(self.row, receipt))
        receipt['endpoints'][0]['motion_evidence']['enabled_forward'] = 1
        self.assertFalse(controller_evidence.verified(row, receipt))
        receipt['endpoints'][0]['motion_evidence']['enabled_forward'] = 0
        receipt['endpoints'][0]['sha256'] = '0'*64
        self.assertFalse(controller_evidence.verified(row, receipt))

    def test_missing_duplicate_wrong_firmware_or_modeled_endpoint_rejected(self):
        receipt = self.evidence(self.row)
        self.assertTrue(controller_evidence.verified(self.row, receipt))
        self.assertFalse(controller_evidence.verified(self.row, {}))
        self.assertFalse(controller_evidence.verified(self.row, dict(receipt, motion_qualified=False)))
        self.assertFalse(controller_evidence.verified(self.row, dict(receipt, nozzle_external=False)))
        self.assertFalse(controller_evidence.verified(self.row, dict(receipt, shared_clock_aligned=False)))
        self.assertFalse(controller_evidence.verified(self.row, dict(receipt, wire_timing_qualified=False)))
        self.assertFalse(controller_evidence.verified(
            self.row, dict(receipt, wire_timing_scope='all electrical collisions')))
        for key, bad in (('abi', 0x57555200), ('ready', 0), ('relative', 1),
                         ('published', 4), ('consumed', 2), ('delivered_bytes', 22),
                         ('mirrored_bytes', 22), ('published_bytes', 0),
                         ('source_origin_ns', 0), ('source_last_ns', 119001),
                         ('receiver_progress_ns', 120001), ('idle_events', 0),
                         ('overlaps', 3), ('late_events', 1), ('overflow_events', 1),
                         ('mirror_errors', 1)):
            bad_uart = self.evidence(self.row)
            bad_uart['endpoints'][0]['uart_timeline'][key] = bad
            self.assertFalse(controller_evidence.verified(self.row, bad_uart), key)
        absent_uart = self.evidence(self.row)
        del absent_uart['endpoints'][0]['uart_timeline']
        self.assertFalse(controller_evidence.verified(self.row, absent_uart))
        missing_wire_timing = dict(receipt)
        del missing_wire_timing['wire_timing_qualified']
        self.assertFalse(controller_evidence.verified(self.row, missing_wire_timing))

    def test_clock_and_motion_integrity(self):
        receipt = self.evidence(self.row)
        unpaced = self.evidence(self.row)
        unpaced['endpoints'][0]['icount'] = 'shift=5,align=off,sleep=off'
        self.assertFalse(controller_evidence.verified(self.row, unpaced))
        self.assertFalse(controller_evidence.verified(self.row, dict(receipt, main_step_external=False)))
        no_steps = self.evidence(self.row)
        no_steps['endpoints'][0]['motion_evidence']['encoder_changes'] = 0
        self.assertFalse(controller_evidence.verified(self.row, no_steps))
        no_timeline = self.evidence(self.row)
        no_timeline['endpoints'][0]['step_timeline']['consumed'] = 19
        self.assertFalse(controller_evidence.verified(self.row, no_timeline))
        self.assertFalse(controller_evidence.verified(self.row, dict(receipt, chronological_step_timeline=False)))
        for key, bad in [('abi', 0x54494D01), ('source_common_origin_ns', 0),
                         ('receiver_origin_ns', 0), ('receiver_progress_ns', 5001)]:
            bad_timeline = self.evidence(self.row)
            bad_timeline['endpoints'][0]['step_timeline'][key] = bad
            self.assertFalse(controller_evidence.verified(self.row, bad_timeline))
        old_rfid_clock = self.evidence(self.row)
        rfid = next(e for e in old_rfid_clock['endpoints'] if e['role'] == 'RFID')
        rfid['icount'] = 'shift=0,align=on,sleep=on'
        self.assertFalse(controller_evidence.verified(self.row, old_rfid_clock))
        wrong_slot = self.evidence(self.row)
        wrong_slot['endpoints'][0]['stock_clock_slot'] = 4
        self.assertFalse(controller_evidence.verified(self.row, wrong_slot))
        wrong_angle = self.evidence(self.row)
        wrong_angle['endpoints'][0]['motion_evidence']['encoder_angle'] += 1
        self.assertFalse(controller_evidence.verified(self.row, wrong_angle))
        dropped = self.evidence(self.row)
        dropped['endpoints'][0]['motion_evidence']['timer_rising'] -= 1
        self.assertFalse(controller_evidence.verified(self.row, dropped))

    def test_calibration_variants_and_endpoint_integrity(self):
        receipt = self.evidence(self.row)
        rounded = self.evidence(self.row)
        rounded['endpoints'][0]['transactions'][1] = self.calibration(
            rounded['endpoints'][0], 0x19, struct.unpack('<f', bytes.fromhex('2f337340'))[0])
        self.assertTrue(controller_evidence.verified(self.row, rounded))
        blank = self.evidence(self.row)
        blank['endpoints'][0]['transactions'][0] = self.calibration(
            blank['endpoints'][0], 0x09, -3.429020771556549e21)
        self.assertFalse(controller_evidence.verified(self.row, blank))
        self.assertFalse(controller_evidence.verified(
            self.row, dict(receipt, modeled_responders=['motor'])))
        self.assertFalse(controller_evidence.verified(
            self.row, dict(receipt, endpoints=receipt['endpoints'][:-1])))
        self.assertFalse(controller_evidence.verified(
            self.row, dict(receipt, endpoints=receipt['endpoints'] + receipt['endpoints'][:1])))
        self.assertFalse(controller_evidence.verified(dict(self.row, extruder_variant='022'), receipt))
        mixed = dict(self.row, extruder_variant='022')
        alternate = self.evidence(mixed)
        self.assertTrue(controller_evidence.verified(mixed, alternate))
        e = next(entry for entry in alternate['endpoints'] if entry['role'] == 'EXTRUDER')
        e['icount'] = 'shift=5,align=on,sleep=on'
        self.assertFalse(controller_evidence.verified(mixed, alternate))
        self.assertFalse(controller_evidence.verified(dict(self.row, motor_variant='022'), receipt))
        receipt['endpoints'][0]['response'] = frame(0x81, bytes.fromhex('000c0100000000000000'))
        self.assertFalse(controller_evidence.verified(self.row, receipt))

    def test_receipt_without_empty_model_file_rejected(self):
        receipt = self.evidence(self.row)
        Path(controller_evidence.RECEIPT).write_text(json.dumps(receipt))
        self.assertFalse(controller_evidence.read(self.row))
        Path('boards').write_text('drive 81\n')
        self.assertFalse(controller_evidence.read(self.row))
        Path('boards').write_text('')
        Path('printer.json').write_text(json.dumps({'mcus': [{'behind': ''}]}))
        self.assertEqual(controller_evidence.read(self.row), controller_evidence.compact(receipt))

    def test_aggregate_rechecks_genuine_evidence(self):
        version = {key: 'test' for key in report.VERSIONS}
        result = dict(self.row, passed=True, versions=version, scribbler_revision='a' * 40,
                      emulation_mode=profiles.GENUINE_STOCK)
        dest = self.directory / (self.row['id'] + '.json')
        dest.write_text(json.dumps(result))
        self.assertFalse(report.summarize_row(self.row, self.directory)[0])
        result['stock_controllers'] = self.evidence(self.row)
        dest.write_text(json.dumps(result))
        self.assertTrue(report.summarize_row(self.row, self.directory)[0])
        result['emulation_mode'] = profiles.PROTOCOL_MODEL
        dest.write_text(json.dumps(result))
        self.assertFalse(report.summarize_row(self.row, self.directory)[0])
        result['emulation_mode'] = profiles.GENUINE_STOCK
        result['scribbler_revision'] = ''
        dest.write_text(json.dumps(result))
        self.assertFalse(report.summarize_row(self.row, self.directory)[0])

    def test_small_zero_require_actual_calibration_reads(self):
        receipt = self.evidence(self.row)
        small, zero = dict(self.row, case='small'), dict(self.row, case='zero')
        self.assertFalse(controller_evidence.verified(small, receipt))
        self.assertFalse(controller_evidence.verified(zero, receipt))
        for entry in receipt['endpoints']:
            if entry['role'] in ('MOTOR', 'EXTRUDER'):
                entry['motion_evidence'] = dict(enabled_forward=0, enabled_reverse=0)
                value = .15 if entry['role'] == 'MOTOR' else .06
                entry['transactions'] = [self.calibration(entry, 0x09, 282.4),
                                         self.calibration(entry, 0x19, value)]
        self.assertTrue(controller_evidence.verified(small, receipt))
        self.assertFalse(controller_evidence.verified(zero, receipt))
        motor = receipt['endpoints'][0]
        motor['transactions'] = [self.calibration(motor, 0x09, 282.4),
                                 self.calibration(motor, 0x19, 0)]
        self.assertFalse(controller_evidence.verified(small, receipt))
        self.assertTrue(controller_evidence.verified(zero, receipt))
        motor['transactions'][1]['origin'] = 'preflight'
        self.assertFalse(controller_evidence.verified(zero, receipt))
