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
    return {'print_stats': {'state': 'printing' if active else 'cancelled'},
            'virtual_sdcard': {'is_active': active, 'file_path': 'warmup.gcode' if active else None},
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
        self.sample.side_effect = [state(), state(True), state(), state()]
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
        exercise.cancel_during_warmup()
        self.command.assert_called_once_with('SDCARD_PRINT_FILE FILENAME=warmup.gcode')
        requests = [json.loads(data) for data in self.client.sendall.call_args_list[1].args[0]
                    .split(b'\x03') if data]
        self.assertEqual([request['method'] for request in requests],
                         ['pause_resume/cancel', 'pause_resume/cancel'])
        self.assertNotEqual(requests[0]['id'], requests[1]['id'])

    def test_duplicate_cleanup_is_rejected(self):
        self.responses(extra='// Canceling the print.')
        with self.assertRaisesRegex(AssertionError, 'Duplicate CANCEL_PRINT cleanup'):
            exercise.cancel_during_warmup()

    def test_post_cancel_file_dispatch_is_rejected(self):
        self.responses(extra='echo: Scribbler warmup continued')
        with self.assertRaisesRegex(AssertionError, 'Virtual SD dispatched'):
            exercise.cancel_during_warmup()

    def test_cancelled_state_requires_heaters_off(self):
        self.responses()
        bad = state()
        bad['extruder']['target'] = 150
        self.sample.side_effect = [state(), state(True), bad]
        with self.assertRaisesRegex(AssertionError, 'Incomplete cancellation'):
            exercise.cancel_during_warmup()

    def test_cancelled_state_requires_no_motion(self):
        self.responses()
        moved = state()
        moved['toolhead']['position'][2] = 2
        self.sample.side_effect = [state(), state(True), state(), moved]
        with self.assertRaisesRegex(AssertionError, 'Unexpected motion'):
            exercise.cancel_during_warmup()


class Startup(unittest.TestCase):
    def test_socket_not_yet_listening(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(directory))
        Path('api').touch()
        with patch.object(exercise.time, 'sleep'), \
                patch.object(exercise, 'rpc', side_effect=[ConnectionRefusedError(),
                    FileNotFoundError(), {'state': 'ready', 'state_message': ''}]) as rpc, \
                patch.object(exercise, 'sample', return_value={
                    'motor_control': {'motor_ready': True},
                    'toolhead': {'homed_axes': ''}}):
            exercise.startup('solo')
        self.assertEqual(rpc.call_count, 3)
