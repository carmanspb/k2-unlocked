"""Reject missing, uncorrelated or invented fault evidence."""
import unittest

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
