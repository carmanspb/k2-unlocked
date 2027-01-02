"""Reject missing, uncorrelated or invented fault evidence."""
import unittest
from unittest.mock import MagicMock, patch

import bus_faults as faults


def frame(body):
    raw = bytes.fromhex(body)
    return raw + bytes([faults.crc(raw[2:])])


class BusFaults(unittest.TestCase):
    def test_split_stream_reassembles_and_preserves_noise(self):
        request = frame('f78404000c0b')
        result = faults.Frames()
        self.assertEqual(list(result.feed(b'noise' + request[:3])), [b'noise'])
        self.assertEqual(list(result.feed(request[3:])), [request])
        self.assertTrue(faults.motor_request(request, 0x84))

    def test_receiver_evidence_requires_original_wire_ownership(self):
        request = frame('f78404000c0b')
        original = frame('f7840b000c0000000000000000')
        bad = faults.damaged(original)
        next_request = frame('f78104000c0b')
        output = (f'rs485 1.000 > {request.hex()}\n'
                  f'rs485 1.001 < {original.hex()}\n'
                  f'rs485 1.002 < {bad.hex()} (unit)\n'
                  f'rs485 1.003 > {next_request.hex()}\n')
        evidence = faults.correlated_window(output, request, bad)
        self.assertEqual(evidence['original_matches'], [(1.001, original.hex())])
        self.assertEqual(evidence['next_tx'], next_request.hex())
        self.assertEqual(evidence['stimulus_count'], 1)
        self.assertEqual(evidence['stimulus_span_s'], 0)
        sustained = output.replace(f'rs485 1.003 > {next_request.hex()}',
                                   f'rs485 1.060 < {bad.hex()} (unit)\n'
                                   f'rs485 1.061 > {next_request.hex()}')
        repeated = faults.correlated_window(sustained, request, bad)
        self.assertEqual(repeated['stimulus_count'], 2)
        self.assertGreater(repeated['stimulus_span_s'], .05)
        self.assertFalse(faults.correlated_window(output, next_request, bad))
        self.assertFalse(faults.correlated_window(output, request, faults.BAD))

    def test_standby_pulse_requires_first_fresh_protection(self):
        request = frame('f78404000c0b')
        original = frame('f7840b000c0000000000000000')
        other = frame('f78104000c0b')
        pulse = (f'rs485 1.000 > {request.hex()}\n'
                 f'rs485 1.001 < {original.hex()}\n'
                 f'rs485 1.002 < {faults.MDLY.hex()}\n'
                 f'rs485 1.070 < {faults.MDLY.hex()}\n'
                 f'rs485 1.080 > {other.hex()}\n')
        fresh = (f'rs485 2.000 > {request.hex()}\n'
                 f'rs485 2.001 < {original.hex()}\n'
                 f'rs485 2.002 > {other.hex()}\n')
        def proof(data):
            return faults.standby_pulse_proof(data, request, faults.MDLY, 0)
        self.assertFalse(proof(pulse))
        verified = proof(pulse + fresh)
        self.assertEqual(verified['fresh_protection']['request_time'], 2.0)
        self.assertFalse(proof(pulse + fresh.replace(original.hex(), faults.BAD.hex()) + fresh))
        self.assertFalse(proof(pulse + fresh.replace(other.hex(), request.hex())))
        self.assertFalse(proof(pulse + fresh.replace('2.002 >', '2.002 <')))
        self.assertFalse(proof(pulse.replace(other.hex(), request.hex()) + fresh))
        self.assertFalse(proof(pulse + fresh + f'rs485 2.003 < {faults.MDLY.hex()}\n'))

    def test_wire_offset_excludes_prior_identical_injection(self):
        request = frame('f78404000c0b')
        original = frame('f7840b000c0000000000000000')
        bad = faults.damaged(original)
        first = f'rs485 1.000 > {request.hex()}\nrs485 1.002 < {bad.hex()}\n'
        second = f'rs485 2.000 > {request.hex()}\nrs485 2.001 < {original.hex()}\n'
        second += f'rs485 2.002 < {bad.hex()}\n'
        self.assertEqual(faults.correlated_window(first + second, request, bad, len(first))
                         ['injected_time'], 2.002)

    def test_storm_exit_requires_attributable_ambiguity_and_owner_loss(self):
        log = ('k2-bus event=lease_detail epoch=1 job=2 address=129 fn=12 outcome=2 '
               'tx_verified=1 disposition=terminal crc=4 unmatched=4\n'
               'k2-bus event=request_completion epoch=1 job=2 status=4\n')
        fault = 'k2-bus event=transport_fault epoch=1 reason=6\n'
        self.assertTrue(faults.storm_fault(log))
        self.assertFalse(faults.storm_fault(log, require_owner_loss=True))
        self.assertTrue(faults.storm_fault(log + fault, require_owner_loss=True))
        self.assertFalse(faults.storm_fault(log.replace('status=4', 'status=0') + fault))
        self.assertFalse(faults.storm_fault(log.replace('address=129', 'address=132') + fault))

    def test_gpio_exit_requires_no_tx_and_actual_blocker(self):
        log = ('k2-bus event=event_verification_conflict epoch=1 job=2 status=10 no_tx=1 fn=12 '
               'blocker_job=3 blocker_address=1 blocker_fn=17 blocker_stage=1 blocker_reply=0\n')
        fault = 'k2-bus event=transport_fault epoch=1 job=3 reason=6\n'
        self.assertTrue(faults.gpio_fault(log + fault, require_owner_loss=True))
        self.assertFalse(faults.gpio_fault(log + fault.replace('job=3', 'job=4'), True))
        self.assertFalse(faults.gpio_fault(log.replace('no_tx=1', 'no_tx=0') + fault))

    def test_original_completion_needs_detail_and_matching_epoch(self):
        summary = ('k2-bus event=lease_recovery_detail epoch=1 job=2 '
                   'disposition=terminal outcome=0 mode=2 first_bad_us=10\n')
        detail = ('k2-bus event=lease_detail epoch=1 job=2 address=132 fn=12 '
                  'tx_verified=1 first_match_us=5\n')
        complete = 'k2-bus event=request_completion epoch=1 job=2 status=0\n'
        self.assertFalse(faults.recovery(summary + detail, 132, 12, 2))
        self.assertFalse(faults.recovery(summary + detail + complete.replace('epoch=1', 'epoch=9'),
                                         132, 12, 2))
        self.assertTrue(faults.recovery(summary + detail + complete, 132, 12, 2))
        self.assertFalse(faults.recovery(summary + detail + complete, 129, 12, 2))
        self.assertFalse(faults.recovery(summary + detail.replace('first_match_us=5', 'first_match_us=15')
                                         + complete, 132, 12, 2))

    def test_startup_owner_loss_requires_exact_a2_and_zero_later_tx(self):
        request = frame('f7010300a2')
        reply = frame('f7011100a2010043465341000000000000000a')
        other = frame('f78104000c0b')
        wire = f'rs485 1.000 > {request.hex()}\n'
        offset = len(wire)
        proof = faults.startup_owner_loss_window(wire, request, reply, offset)
        self.assertEqual(proof['receiver_replies'], [])
        self.assertEqual(proof['subsequent_tx'], [])
        self.assertEqual(len(faults.startup_owner_loss_token(proof)), 64)
        self.assertFalse(faults.startup_owner_loss_window('', request, reply, offset))
        self.assertFalse(faults.startup_owner_loss_window(wire, request, faults.damaged(reply), offset))
        self.assertFalse(faults.startup_owner_loss_window(wire, request, request, offset))
        self.assertFalse(faults.startup_owner_loss_window(wire, request, reply, 0))
        self.assertFalse(faults.startup_owner_loss_window(wire + wire, request, reply, offset))
        early_probe = wire + f'rs485 1.100 > {other.hex()}\n'
        selected = early_probe + 'rs485 2.000 > f7010300a2da\n'
        # Historical stock CFS answers the second address scan after A0.
        observed = bytes.fromhex('f7011100a2010043465341000000000000000ac9')
        self.assertTrue(faults.startup_a2_pair(request, observed))
        later = faults.startup_owner_loss_window(selected, request, observed, len(selected))
        self.assertEqual(later['request_time'], 2.0)
        self.assertFalse(faults.startup_owner_loss_window(
            wire + f'rs485 1.001 < {reply.hex()}\n', request, reply, offset))
        self.assertFalse(faults.startup_owner_loss_window(
            wire + f'rs485 1.001 > {other.hex()}\n', request, reply, offset))

    def test_genuine_motor_proxy_checks_wire_count_and_no_replay(self):
        request = frame('f78404000c0b')
        response = frame('f7840b000c0000000000000000')
        wrong = frame('f7840b000c0100000000000000')
        wire = f'rs485 1.000 > {request.hex()}\n'
        reply = f'rs485 1.001 < {response.hex()}\n'
        self.assertTrue(faults.motor_proxy_window(wire, request, response, len(wire), 'motor-timeout'))
        self.assertFalse(faults.motor_proxy_window(wire + reply, request, response,
                                                   len(wire), 'motor-timeout'))
        self.assertTrue(faults.motor_proxy_window(wire + reply * 2, request, response,
                                                  len(wire), 'motor-duplicate'))
        self.assertFalse(faults.motor_proxy_window(wire + reply * 2 + wire, request,
                                                   response, len(wire), 'motor-duplicate'))
        self.assertFalse(faults.motor_proxy_window(wire + reply, request, response,
                                                   len(wire), 'motor-duplicate'))
        self.assertFalse(faults.motor_proxy_window(wire + reply.replace(response.hex(), wrong.hex()),
                                                   request, response, len(wire), 'motor-late'))

    def test_motor_terminal_requires_native_typed_lease_and_ack(self):
        base = ('k2-bus event=lease_detail epoch=1 job=2 address=132 fn=12 '
                'outcome=1 tx_verified=1 disposition=terminal first_match_us=-1 duplicate=0\n'
                'k2-bus event=request_completion epoch=1 job=2 status=3\n')
        self.assertTrue(faults.motor_terminal(base, 132, 'motor-timeout'))
        self.assertFalse(faults.motor_terminal(base.replace('status=3', 'status=0'),
                                               132, 'motor-timeout'))
        self.assertFalse(faults.motor_terminal(base, 132, 'motor-duplicate'))
        duplicate = base.replace('outcome=1', 'outcome=2').replace('status=3', 'status=4')
        self.assertFalse(faults.motor_terminal(duplicate, 132, 'motor-duplicate'))
        self.assertTrue(faults.motor_terminal(duplicate.replace('duplicate=0', 'duplicate=1'),
                                              132, 'motor-duplicate'))

    def test_proxy_does_not_fabricate_motor_responses(self):
        request = frame('f78404000c0b')
        response = frame('f7840b000c0000000000000000')
        late = frame('f7840b000c0100000000000000')
        for kind in faults.MOTOR_FAULTS:
            with self.subTest(kind=kind):
                row = {'model': 'K2Plus', 'fault': 'active-' + kind}
                driver = faults.Driver(row)
                driver.request = request
                client = MagicMock()
                with patch('mcu_wire.capture_offsets', return_value={'0': {}, '1': {}}), \
                     patch.object(faults.Path, 'stat', return_value=MagicMock(st_size=100)), \
                     patch.object(driver, 'record') as record:
                    # Unrelated unhealthy or differently scoped response must
                    # be faithfully forwarded, not treated as the armed stimulus.
                    driver.motor_response(client, late)
                    client.sendall.assert_called_once_with(late)
                    self.assertFalse(driver.sent)
                    client.reset_mock()
                    driver.motor_response(client, response)
                    self.assertTrue(driver.sent)
                    self.assertEqual(driver.actual_motor_reply, response)
                    self.assertEqual(record.call_args.kwargs['response'], response.hex())
                    if kind == 'motor-duplicate':
                        client.sendall.assert_called_once_with(response * 2)
                    else:
                        client.sendall.assert_not_called()
