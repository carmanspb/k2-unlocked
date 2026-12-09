"""Reject checkpoint substitution while allowing same-run recovery after failure."""

import hashlib
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workflow_checkpoint as checkpoint


class WorkflowCheckpointTests(unittest.TestCase):
    def restore(self, root, *, changed_run=False, changed_digest=False, expired=False, missing=False):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.writestr('release-candidate.json', b'original request')
        payload = stream.getvalue()
        record = {'id': 456, 'name': 'verified-release-proposal', 'expired': expired,
                  'workflow_run': {'id': 123, 'head_sha': 'a' * 40},
                  'digest': 'sha256:' + ('b' * 64 if changed_digest else hashlib.sha256(payload).hexdigest())}
        run = {'id': 123, 'head_sha': 'b' * 40 if changed_run else 'a' * 40,
               'head_branch': 'main', 'event': 'workflow_dispatch',
               'path': '.github/workflows/propose-release-candidate.yml',
               'head_repository': {'full_name': checkpoint.REPOSITORY}, 'conclusion': 'failure'}
        transport = SimpleNamespace(github_json=lambda repository, endpoint: run if endpoint.endswith('/123') else {
            'total_count': 0 if missing else 1, 'artifacts': [] if missing else [record]},
            members=lambda archive: {item.filename: item for item in archive.infolist()})
        def download(args, stdout, **kwargs):
            stdout.write(payload)
        with patch.object(checkpoint.subprocess, 'run', side_effect=download):
            return checkpoint.restore('verified-release-proposal', root / 'restored',
                'propose-release-candidate.yml', transport,
                environment={'GITHUB_RUN_ID': '123', 'GITHUB_SHA': 'a' * 40})

    def test_restores_exact_same_run_checkpoint_even_after_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(self.restore(root)['id'], 456)
            self.assertEqual((root / 'restored/release-candidate.json').read_bytes(), b'original request')

    def test_missing_checkpoint_is_a_first_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(self.restore(root, missing=True))
            self.assertFalse((root / 'restored').exists())

    def test_changed_source_corruption_and_expiration_fail_closed(self):
        for option in ['changed_run', 'changed_digest', 'expired']:
            with self.subTest(option=option), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaises(ValueError):
                    self.restore(root, **{option: True})
                self.assertFalse((root / 'restored').exists())
