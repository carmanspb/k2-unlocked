"""Exercise the cancellation harness without the separately pinned emulator."""
import importlib
import json
import sys
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


def require(condition, message):
    if not condition:
        raise AssertionError(message)


# run.py is supplied by the pinned Scribbler source at runtime, not in Git.
with patch.dict(sys.modules, {'run': SimpleNamespace(command=None, require=require,
                                                     rpc=None, sample=None)}):
    exercise = importlib.import_module('exercise')


def state(active=False):
    return {'print_stats': {'state': 'printing' if active else 'cancelled', 'info': {'current_layer': 0}},
            'virtual_sdcard': {'is_active': active, 'file_path': exercise.FILE if active else None},
            'pause_resume': {'is_paused': False},
            'heater_bed': {'target': 50 if active else 0},
            'extruder': {'target': 150 if active else 0},
            'toolhead': {'position': [0, 0, 0, 0], 'homed_axes': ''}}


def reply(request_id):
    return {'id': request_id, 'result': {}}


def output(body):
    return {'params': {'response': body}}


class RepeatCancel(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(directory))
        Path('gcodes').mkdir()
        self.client = MagicMock()
        self.client.__enter__.return_value = self.client
        self.enterContext(patch.object(exercise.socket, 'socket', return_value=self.client))
        self.command = self.enterContext(patch.object(exercise, 'command'))
        self.sample = self.enterContext(patch.object(exercise, 'sample'))
        self.sample.return_value = state()
        self.enterContext(patch.object(exercise, 'rpc', return_value={
            'status': {'display_status': {'activity': {'phase': 'heating_bed'}}}}))

    def responses(self, extra=None):
        replies = [reply(1), output('// Waiting for the bed to settle at 50 C.'), reply(3),
                   output('// Canceling the print.')]
        if extra is not None:
            replies.append(output(extra))
        replies.extend([reply(2), reply(4)])
        stream = b''.join(json.dumps(item).encode() + b'\x03' for item in replies)
        # Cover arbitrarily split and coalesced webhooks frames.
        self.client.recv.side_effect = [stream[:9], stream[9:], b'']

    def test_repeated_webhooks_cancel(self):
        self.responses()
        exercise.cancel('repeat production warmup cancel', repeats=2)
        self.command.assert_not_called()
        requests = [json.loads(data) for data in self.client.sendall.call_args_list[1].args[0]
                    .split(b'\x03') if data]
        self.assertEqual([request['method'] for request in requests],
                         ['pause_resume/cancel', 'pause_resume/cancel'])
        self.assertNotEqual(requests[0]['id'], requests[1]['id'])

    def test_duplicate_cleanup_is_rejected(self):
        self.responses(extra='// Canceling the print.')
        with self.assertRaisesRegex(AssertionError, 'Duplicate/missing CANCEL_PRINT cleanup'):
            exercise.cancel('repeat production warmup cancel', repeats=2)

    def test_cancelled_state_requires_heaters_off(self):
        self.responses()
        bad = state()
        bad['extruder']['target'] = 150
        self.sample.return_value = bad
        with self.assertRaisesRegex(AssertionError, 'Incomplete cancelled'):
            exercise.cancel('repeat production warmup cancel', repeats=2)

    def test_external_mapping_uses_discovered_slot(self):
        self.assertIn('MAP=0:0', exercise.start_command(False, {'box': {'slots': [
            {'index': 0, 'external': True}]}}))
        self.assertIn('MAP=0:16', exercise.start_command(False, {'box': {'slots': [
            {'index': 0, 'external': False}, {'index': 16, 'external': True}]}}))

    def test_cancelled_state_requires_file_closed(self):
        self.responses()
        bad = state()
        bad['virtual_sdcard']['file_path'] = exercise.FILE
        self.sample.return_value = bad
        with self.assertRaisesRegex(AssertionError, 'Incomplete cancelled'):
            exercise.cancel('repeat production warmup cancel', repeats=2)


class WebhooksTimeout(unittest.TestCase):
    def test_preparation_can_serialize_beyond_normal_command_timeout(self):
        for timeout, accepted in ((600, False), (1200, True)):
            with self.subTest(timeout=timeout):
                api = exercise.Webhooks(timeout)
                api.replies, api.outputs = {}, []
                api.stream = iter([output('probe contact'), reply(1)])
                with patch.object(exercise.time, 'monotonic', side_effect=[0, 720, 721]):
                    if accepted:
                        self.assertEqual(api.wait([1]), [reply(1)])
                    else:
                        with self.assertRaisesRegex(AssertionError, 'Webhooks response timed out'):
                            api.wait([1])

    def test_long_preparation_timeout_still_enforced(self):
        api = exercise.Webhooks(1200)
        api.replies, api.outputs = {}, []
        api.stream = iter([output('probe contact')])
        with patch.object(exercise.time, 'monotonic', side_effect=[0, 1201]):
            with self.assertRaisesRegex(AssertionError, 'Webhooks response timed out'):
                api.wait([1])


class Checkpoints(unittest.TestCase):
    def test_genuine_heater_telemetry_reuses_actual_snapshot(self):
        observed = state(active=True)
        observed['display_status'] = {'activity': {'phase': 'heating_nozzle', 'message': 'Temperature'}}
        observed['extruder'] = {'target': 140., 'temperature': 139.1, 'power': .26}
        observed['heater_bed'] = {'target': 50., 'temperature': 49.8, 'power': .08}
        with patch.object(exercise.Path, 'is_file', return_value=True), \
                patch.object(exercise, 'snapshot', return_value=observed) as sample, \
                patch.object(exercise, 'rpc') as rpc, \
                patch('builtins.print') as output:
            result = exercise.wait_for('temperature', lambda s: True)
        self.assertIs(result, observed)
        self.assertEqual(sample.call_count, 1)
        rpc.assert_not_called()
        report = next(c.args[0] for c in output.call_args_list
                      if c.args[0].startswith('K2 THERMAL '))
        thermal = json.loads(report.removeprefix('K2 THERMAL '))
        self.assertEqual(thermal['extruder'], observed['extruder'])
        self.assertEqual(thermal['bed'], observed['heater_bed'])
        self.assertEqual(thermal['phase'], 'heating_nozzle')

    def test_poll_observes_phase_and_finishes_at_checkpoint(self):
        first = state(active=True)
        first['display_status'] = {'activity': {'phase': 'homing'}}
        second = state(active=True)
        second['display_status'] = {'activity': {'phase': 'heating_bed'}}
        with patch.object(exercise, 'snapshot', side_effect=[first, second]) as sample, \
                patch.object(exercise.time, 'sleep'):
            result = exercise.wait_for('bed wait', lambda s: exercise.phase(s) == 'heating_bed')
        self.assertIs(result, second)
        self.assertEqual(sample.call_count, 2)

    def test_poll_rejects_premature_cancellation(self):
        with patch.object(exercise, 'snapshot', return_value=state()):
            with self.assertRaisesRegex(AssertionError, 'Print ended before'):
                exercise.wait_for('required extrusion', lambda s: False)


class Startup(unittest.TestCase):
    def test_wait_for_controller_readiness_before_using_topology(self):
        for units in (0, 1, 2, 4):
            with self.subTest(units=units):
                def snapshot(phase):
                    return {'motor_control': {'motor_ready': True},
                            'toolhead': {'homed_axes': ''},
                            'box': {'driver_ready': True, 'data_ready': True,
                                    'boxes': [{'online': True}] * units,
                                    'startup_phase': phase, 'cfs_ready': phase == 'ready'}}
                ready = snapshot('ready')
                with patch.object(Path, 'exists', return_value=True), \
                        patch.object(exercise.time, 'sleep'), \
                        patch.object(exercise, 'rpc', return_value={'state': 'ready', 'state_message': ''}), \
                        patch.object(exercise, 'sample', side_effect=[
                            snapshot('discovering'), snapshot('initializing'), ready]) as sample, \
                        patch.object(exercise.topology, 'discover', return_value={}) as discover:
                    exercise.startup('cfs' if units else 'solo', units)
                self.assertEqual(sample.call_count, 3)
                if units:
                    discover.assert_called_once_with(units, ready['box'])
                else:
                    discover.assert_not_called()

    def test_cfs_startup_failure_reports_reason(self):
        with patch.object(Path, 'exists', return_value=True), \
                patch.object(exercise.time, 'sleep'), \
                patch.object(exercise, 'rpc', return_value={'state': 'ready', 'state_message': ''}), \
                patch.object(exercise, 'sample', return_value={
                    'motor_control': {'motor_ready': True}, 'toolhead': {'homed_axes': ''},
                    'box': {'data_ready': True, 'cfs_ready': False, 'startup_phase': 'error',
                            'startup_error': 'CFS 2 disconnected'}}):
            with self.assertRaisesRegex(AssertionError, 'CFS 2 disconnected'):
                exercise.startup('cfs')

    def test_genuine_terminal_motor_failure_is_not_a_generic_timeout(self):
        with patch.object(Path, 'is_file', return_value=True):
            with self.assertRaisesRegex(RuntimeError, 'applying motor calibration'):
                exercise.terminal_motor_failure('!! motor control startup failed while applying motor calibration')
            with self.assertRaisesRegex(RuntimeError, 'apply_overrides'):
                exercise.terminal_motor_failure('startup step failed: apply_overrides')
            exercise.terminal_motor_failure('startup step 5/7 apply_overrides')
        with patch.object(Path, 'is_file', return_value=False):
            exercise.terminal_motor_failure('startup step failed: apply_overrides')

    def test_socket_not_yet_listening(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(directory))
        Path('api').touch()
        with patch.object(exercise.time, 'sleep'), \
                patch.object(exercise, 'rpc', side_effect=[ConnectionRefusedError(),
                    FileNotFoundError(), {'state': 'ready', 'state_message': ''}]) as rpc, \
                patch.object(exercise, 'sample', return_value={
                    'motor_control': {'motor_ready': True},
                    'toolhead': {'homed_axes': ''},
                    'box': {'driver_ready': True, 'boxes': []}}):
            exercise.startup('solo')
        self.assertEqual(rpc.call_count, 3)

class RealFixtures(unittest.TestCase):
    def test_neutral_orca_fixture_structure(self):
        folder = Path(exercise.__file__).with_name('fixtures')
        for model in ('K2Plus', 'K2Pro'):
            for case in ('solo', 'cfs'):
                with self.subTest(model=model, case=case):
                    lines = (folder / f'{model}-{case}.gcode').read_text().splitlines()
                    self.assertTrue(any('generated by OrcaSlicer 2.5.4' in line for line in lines))
                    self.assertIn('; CONFIG_BLOCK_START', lines)
                    self.assertIn('; CONFIG_BLOCK_END', lines)
                    self.assertIn('START_PRINT EXTRUDER_TEMP=220 BED_TEMP=50', lines)
                    self.assertIn('END_PRINT', lines)
                    self.assertIn('SET_PRINT_STATS_INFO TOTAL_LAYER=3', lines)
                    self.assertEqual([line for line in lines if line.startswith('SET_PRINT_STATS_INFO CURRENT_LAYER=')],
                                     [f'SET_PRINT_STATS_INFO CURRENT_LAYER={i}' for i in range(1,4)])
                    self.assertFalse(any(line.startswith(('PRINT_WARMUP', 'PAUSE')) for line in lines))
                    tools = [line for line in lines if line in ('T0', 'T1')]
                    changes = [tool for i, tool in enumerate(tools) if i == 0 or tools[i-1] != tool]
                    self.assertEqual(changes, ['T0','T1','T0','T1'] if case == 'cfs' else ['T0'])


class ReleasePrint(unittest.TestCase):
    def test_smoke_uses_production_commands_and_tool_sequence(self):
        for cfs in (False, True):
            lines = exercise.smoke.print_file(cfs).splitlines()
            commands = [line for line in lines if not line.startswith(';')]
            self.assertLessEqual(len(commands), 60)
            self.assertIn('START_PRINT EXTRUDER_TEMP=220 BED_TEMP=50', commands)
            self.assertEqual(commands[-1], 'END_PRINT')
            self.assertEqual([s for s in commands if s.startswith('T')],
                             ['T0', 'T1', 'T0', 'T1'] if cfs else ['T0'])
            self.assertEqual([s for s in commands if s.startswith('SET_PRINT_STATS_INFO CURRENT')],
                             [f'SET_PRINT_STATS_INFO CURRENT_LAYER={n}' for n in (1, 2, 3)])
            for axis in 'XYZ':
                self.assertTrue(any(s.startswith('G1 ' + axis) for s in commands))
            self.assertTrue(any(' E-' in s for s in commands))
            self.assertTrue(any(' E0.' in s for s in commands))

    def test_model_bounds_and_saved_mesh_evidence(self):
        for model, limit in [('K2Plus', 345), ('K2Pro', 295)]:
            cfg = exercise.smoke.profile(model)
            for axis in 'xy':
                self.assertIn(f'max_{axis}: {limit}', cfg)
            mesh = exercise.smoke.points()
            self.assertEqual(mesh[5][5], 0)
            active = {'bed_mesh': {'probed_matrix': mesh},
                      'heater_bed': {'target': 50}, 'extruder': {'target': 220}}
            directory = self.enterContext(tempfile.TemporaryDirectory())
            with chdir(directory), patch.object(exercise, 'startup'), patch.object(exercise, 'start'), \
                    patch.object(exercise, 'wait_active', return_value=active), \
                    patch.object(exercise, 'finish_print') as finish:
                Path('gcodes').mkdir()
                exercise.exercise(model, 'solo', 'smoke')
                mesh[0][1] += 0.001
                with self.assertRaisesRegex(AssertionError, 'saved default mesh'):
                    exercise.exercise(model, 'solo', 'smoke')
                finish.assert_called_once()


class InitializingAdmission(unittest.TestCase):
    def setUp(self):
        self.before = {'box': {'topology_ready': True, 'cfs_ready': False, 'startup_phase': 'initializing',
                               'boxes': [{'address': i, 'online': True} for i in (1, 2)],
                               'operation': None},
                       'virtual_sdcard': {'is_active': False, 'file_path': None}}
        self.api = MagicMock()
        self.api.__enter__.return_value = self.api
        self.enterContext(patch.object(exercise, 'Webhooks', return_value=self.api))
        self.enterContext(patch.object(exercise.shutil, 'copyfile'))
        self.snapshot = self.enterContext(patch.object(exercise, 'snapshot', return_value=self.before))

    def test_real_command_specific_rejection_and_no_job(self):
        self.api.wait.return_value = [{'error': {'message': 'CFS is initializing. Please wait.'}}]
        exercise.verify_initializing_admission('K2Pro', 2, self.before)
        self.assertIn('MAP=0:0,1:5', self.api.send.call_args.args[0][1]['script'])

    def test_acceptance_or_unrelated_error_fails(self):
        for reply in ({'result': {}}, {'error': {'message': 'Printer not ready'}}):
            self.api.wait.return_value = [reply]
            with self.assertRaisesRegex(AssertionError, 'specifically rejected'):
                exercise.verify_initializing_admission('K2Pro', 2, self.before)
        self.api.wait.return_value = [{'error': {'message': 'CFS is initializing. Please wait.'}}]
        self.snapshot.return_value = dict(self.before, virtual_sdcard={'is_active': True, 'file_path': 'real-print.gcode'})
        with self.assertRaisesRegex(AssertionError, 'changed active job'):
            exercise.verify_initializing_admission('K2Pro', 2, self.before)
