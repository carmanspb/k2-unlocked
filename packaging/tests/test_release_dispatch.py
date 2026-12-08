"""Keep downstream POST retries bound to their original complete request."""

import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_dispatch as dispatch


class DispatchCheckpointTests(unittest.TestCase):
    def checkpoint(self, root, request, records):
        artifacts = [{'name': name} for name in records]
        transport = SimpleNamespace(github_json=lambda repository, endpoint: {
            'total_count': len(artifacts), 'artifacts': artifacts})
        def restore(name, destination, workflow, transport):
            destination.mkdir()
            filename = 'intent.json' if name == 'release-dispatch-intent' else 'dispatched-workflow.json'
            (destination / filename).write_text(json.dumps(records[name]))
        with patch.dict(dispatch.os.environ, {'GITHUB_RUN_ID': '123'}), \
                patch.object(dispatch, 'restore', side_effect=restore):
            return dispatch.checkpoint(request, root / 'intent', transport)

    def request(self):
        return {'repository': 'carmanspb/k2-unlocked-package-feed', 'workflow': 'prepare-release.yml',
                'ref': 'main', 'inputs': {'selection-json': '{"components": ["fluidd"]}'}}

    def test_first_attempt_preserves_complete_dispatch_intent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            intent, receipt = self.checkpoint(root, self.request(), {})
            self.assertFalse(intent)
            self.assertIsNone(receipt)
            self.assertEqual(json.loads((root / 'intent/intent.json').read_text()), self.request())

    def test_retry_restores_native_run_id_without_selecting_another_run(self):
        request = self.request()
        original = {**request, 'run_id': 456, 'workflow_commit': 'a' * 40}
        with tempfile.TemporaryDirectory() as directory:
            intent, receipt = self.checkpoint(Path(directory), request, {
                'release-dispatch-intent': request, 'workflow-dispatch-456-1': original})
            self.assertTrue(intent)
            self.assertEqual(receipt, original)

    def test_ambiguous_post_or_changed_selection_needs_reconciliation(self):
        request = self.request()
        for records in [{'release-dispatch-intent': request},
                        {'workflow-dispatch-456-1': {**request, 'run_id': 456, 'inputs': {'selection-json': 'different'}}},
                        {'workflow-dispatch-456-1': {**request, 'run_id': 456},
                         'workflow-dispatch-789-2': {**request, 'run_id': 789}}]:
            with self.subTest(records=records), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaises(ValueError):
                    self.checkpoint(root, request, records)
                self.assertFalse((root / 'intent').exists())
