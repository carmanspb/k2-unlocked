"""Require independent terminal and reception evidence for fault cases."""
import json
import unittest

import report
import bus_faults as faults


class FaultReport(unittest.TestCase):
    def output(self, case, result):
        return '\n'.join(("Loaded MCU 'mcu'", "Loaded MCU 'nozzle_mcu'",
                          'Machine model: Creality K2 Plus',
                          'K2 GUEST 6.18-test', 'K2 EXIT 0',
                          'k2-panel-enabled=' + report.PANELS['K2Plus'],
                          'K2 STEP hardware bus ready', 'K2 STEP motors ready',
                          'K2 STEP production homed and meshed',
                          'K2 STEP saved mesh reused',
                          'K2 FAULT ARM ' + case,
                          'K2 FAULT RESULT ' + json.dumps(result)))

    def verify(self, case, result, actor=(), extra=''):
        row = {'model': 'K2Plus', 'fault': case}
        return report.verify_fault(row, self.output(case, result) + '\n' + extra,
                                   {'kernel_release': '6.18-test'}, actor)[0]

    def test_startup_owner_loss_demands_exact_pre_ready_held_response(self):
        case = 'startup-owner-loss'
        body = bytes.fromhex('f7010300a2')
        request = body + bytes([faults.crc(body[2:])])
        body = bytes.fromhex('f7011100a2010043465341000000000000000a')
        response = body + bytes([faults.crc(body[2:])])
        wire = f'rs485 1.000 > {request.hex()}\n'
        proof = faults.startup_owner_loss_window(wire, request, response, len(wire))
        token = faults.startup_owner_loss_token(proof)
        log = 'k2-bus event=transport_fault epoch=2 job=3 address=1 fn=162 reason=6\n'
        result = dict(case=case, outcome='owner-revoked',
                      before=dict(motor_ready=False, printing=False, connected=True,
                                  startup='discovering', generation=1),
                      owner_pid=19, owner_exit=-9, daemon_exit=1, socket_closed=True,
                      elapsed_s=.1, terminal=faults.startup_owner_terminal(log), token=token)
        from profiles import CFS
        row = dict(model='K2Plus', fault=case, genuine=True, box='G32-153')
        actor = [dict(event='stock-cfs-response-held', host_mono_ns=1, endpoint='box1',
                      sha256=CFS['G32-153'][1], request=request.hex(), response=response.hex()),
                 dict(event='startup-receiver-ack', host_mono_ns=2, token=token, **proof),
                 dict(event='startup-receiver-final', host_mono_ns=3, token=token, **proof)]
        output = self.output(case, result).replace('K2 STEP motors ready\n', '').replace(
            'K2 STEP production homed and meshed\n', '').replace('K2 STEP saved mesh reused\n', '')
        output += '\nK2 FAULT STARTUP BEFORE ' + json.dumps(result['before'])
        output += '\nK2 BUS LOG\n' + log + 'K2 LOG\n'
        def verify(out, records):
            return report.verify_fault(row, out, {'kernel_release':'6.18-test'}, records)
        missing, verified = verify(output, actor)
        self.assertFalse(missing)
        self.assertTrue(report.startup_result_verified(row, verified, verified['startup_scope']))
        self.assertTrue(verify(output, actor[:-1])[0])
        self.assertTrue(verify(output + 'K2 STEP motors ready\n', actor)[0])
        self.assertTrue(verify(output.replace('reason=6', 'reason=4'), actor)[0])
        self.assertTrue(verify(output.replace('"socket_closed": true', '"socket_closed": false'), actor)[0])
        self.assertTrue(verify(output, [dict(actor[0], sha256='0'*64), *actor[1:]])[0])
        self.assertTrue(verify(output, [*actor[:2], dict(actor[2], subsequent_tx=['bad'])])[0])
        self.assertFalse(report.valid_trace(row, {}, dict(slots=[1], strokes=0, feed_timeouts=0)))
        self.assertTrue(report.valid_trace(row, {}, dict(slots=[0], strokes=0, feed_timeouts=0)))

    def test_standby_crash_requires_actual_signal_and_revocation(self):
        case = 'standby-daemon-crash'
        result = {'case': case, 'outcome': 'shutdown',
                  'before': {'connected': True, 'motor_ready': True, 'printing': False},
                  'state': {'printer': 'shutdown', 'motor_ready': False, 'printing': False},
                  'reason': 'Motor bus disconnected: reader_error'}
        self.assertIn('actual guest daemon signal', self.verify(case, result))
        self.assertFalse(self.verify(case, result, extra='K2 FAULT SIGNAL SIGKILL'))
        result['reason'] = 'Unrelated thermal fault'
        self.assertIn('typed actionable shutdown cause',
                      self.verify(case, result, extra='K2 FAULT SIGNAL SIGKILL'))
        result['reason'] = 'Motor bus disconnected: reader_error'
        result['state']['motor_ready'] = True
        self.assertIn('protective shutdown revoked motion/print authority',
                      self.verify(case, result, extra='K2 FAULT SIGNAL SIGKILL'))

    def test_active_recovery_needs_receiver_proof_and_actual_print(self):
        case = 'active-crc'
        log = ('k2-bus event=lease_recovery_detail epoch=1 job=2 '
               'disposition=terminal outcome=0 mode=2 first_bad_us=10\n'
               'k2-bus event=lease_detail epoch=1 job=2 address=132 fn=12 '
               'tx_verified=1 first_match_us=5\n'
               'k2-bus event=request_completion epoch=1 job=2 status=0\n')
        proof = faults.recovery(log, 132, 12, 2)
        result = {'case': case, 'outcome': 'complete', 'recovery': proof,
                  'state': {'printer': 'ready', 'connected': True, 'motor_ready': True,
                            'print_state': 'complete'}}
        extra = 'K2 STEP production complete\nK2 BUS LOG\n' + log + 'K2 LOG\n'
        self.assertIn('receiver-certified injection inside original lease',
                      self.verify(case, result, extra=extra))
        actor = [{'event': 'receiver-verified', 'request': 'f78404000c0b95',
                  'original_matches': [[1.0, 'f7840b000c0000000000000000fb']]}]
        self.assertFalse(self.verify(case, result, actor, extra))
        self.assertIn('actual completed print count', self.verify(case, result, actor))
        actor[0]['request'] = 'f78104000c0b95'
        self.assertIn('original response and recovery refer to same wire operation',
                      self.verify(case, result, actor, extra))
        actor[0]['request'] = 'f78404000c0b95'
        self.assertIn('unique verified original lease recovery', self.verify(
            case, result, actor, extra.replace('K2 LOG\n', log.replace('job=2', 'job=3') + 'K2 LOG\n')))
        proof['status'] = 1
        self.assertIn('unique verified original lease recovery', self.verify(case, result, actor, extra))

    def test_standby_continuation_requires_matched_receipt_and_health(self):
        case = 'standby-mdly'
        request = 'f78404000c0b95'
        reply = 'f7840b000c0000000000000000fb'
        next_tx = 'f70103ff0a5c'
        original = dict(request=request, request_time=1.0, injected_time=1.002,
                        original_matches=[[1.001, reply]], stimulus_count=2,
                        stimulus_span_s=.1, next_tx=next_tx)
        fresh = dict(request_time=2.0, reply_time=2.001, reply=reply, next_tx=next_tx)
        receipt = faults.standby_token(dict(original=original, fresh_protection=fresh))
        actor = [dict(event='receiver-verified', **original,
                      fresh_protection=fresh, standby_ack=receipt)]
        counters = {key: 1 for key in faults.STANDBY_COUNTERS}
        before = dict(printer='ready', connected=True, motor_ready=True, printing=False,
                      print_state='complete', instance=1, generation=1, counters=counters)
        after = dict(before, counters=dict(counters, ipc_requests=3, completions=3))
        result = dict(case=case, outcome='complete', standby_before=before,
                      standby_after=after, standby_ack=receipt, state=after)
        prints = 'K2 STEP production complete\n' * 2
        self.assertFalse(self.verify(case, result, actor, prints))
        self.assertIn('actual completed print count', self.verify(case, result, actor))
        self.assertIn('verified standby pulse and fresh protection without replay',
                      self.verify(case, dict(result, standby_ack='b' * 64), actor, prints))
        changed = dict(after, counters=dict(after['counters'], read_fenced=2))
        self.assertIn('same healthy standby generation with advancing completions',
                      self.verify(case, dict(result, standby_after=changed), actor, prints))
        actor[0]['fresh_protection'] = {}
        self.assertIn('verified standby pulse and fresh protection without replay',
                      self.verify(case, result, actor, prints))

    def test_emergency_commands_and_responses_are_distinct_mcus(self):
        main = dict(event='mcu-emergency-verified', mcu='mcu', commands=1,
                    shutdown_responses=1, dictionary_sha256='a' * 64, single_identify=True,
                    motion_before_emergency=True, scope='whole_run')
        nozzle = dict(main, mcu='nozzle_mcu')
        self.assertFalse(report.verify_mcu_emergency([main, main]))
        self.assertFalse(report.verify_mcu_emergency([main, dict(nozzle, shutdown_responses=0)]))
        self.assertTrue(report.verify_mcu_emergency([main, nozzle]))
        self.assertFalse(report.verify_mcu_emergency([main, nozzle], require_injection_scope=True))
        self.assertTrue(report.verify_mcu_emergency([dict(main, scope='post_injection'),
                                                     dict(nozzle, scope='post_injection')], True))

    def test_active_shutdown_requires_actual_wire_and_bounded_observation(self):
        case = 'active-daemon-crash'
        result = {'case': case, 'outcome': 'shutdown',
                  'before': {'connected': True, 'motor_ready': True, 'printing': True},
                  'state': {'printer': 'shutdown', 'motor_ready': False, 'printing': False},
                  'reason': 'Motor bus disconnected: reader_error', 'shutdown_observation_s': 1.0}
        main = dict(event='mcu-emergency-verified', mcu='mcu', commands=1,
                    shutdown_responses=1, dictionary_sha256='a' * 64, single_identify=True,
                    motion_before_emergency=True, scope='whole_run')
        actor = [main, dict(main, mcu='nozzle_mcu')]
        self.assertFalse(self.verify(case, result, actor, 'K2 FAULT SIGNAL SIGKILL'))
        self.assertIn('actual command and shutdown response from each standard MCU',
                      self.verify(case, result, [main], 'K2 FAULT SIGNAL SIGKILL'))
        result['shutdown_observation_s'] = 6
        self.assertIn('bounded observation of revoked authority and serial ACK drain',
                      self.verify(case, result, actor, 'K2 FAULT SIGNAL SIGKILL'))

    def test_jam_requires_slot_b_change_and_feed_path_reason(self):
        state = {'recovery': {'blocked': True, 'target': 1, 'reason': 'Filament stopped moving'},
                 'operation': {'kind': 'change', 'target': 1}}
        self.assertTrue(faults.jam_recovery(state))
        state['recovery']['target'] = 0
        self.assertFalse(faults.jam_recovery(state))
        state['recovery']['target'] = 1
        state['recovery']['reason'] = 'CFS connection error'
        self.assertFalse(faults.jam_recovery(state))


if __name__ == '__main__':
    unittest.main()
