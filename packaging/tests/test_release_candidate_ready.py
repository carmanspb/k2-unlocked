"""Fail closed for candidate readiness while permitting ordinary promotions."""

import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_candidate_ready as ready


class CandidateReadinessTests(unittest.TestCase):
    def setUp(self):
        self.source = 'a' * 40
        self.raw = json.dumps({'schema_version': 1, 'channel': 'stable', 'full_firmware': False,
            'orchestration': {'request_id': 123, 'workflow_commit': 'b' * 40}}).encode()
        self.selected = json.loads(self.raw)
        self.run = {'id': 7, 'head_sha': self.source, 'head_branch': 'develop',
                    'path': ready.WORKFLOW, 'event': 'push',
                    'head_repository': {'full_name': ready.state.REPOSITORY},
                    'status': 'completed', 'conclusion': 'success'}

    def test_docs_only_changes_reuse_assembly_but_runtime_markdown_and_renames_do_not(self):
        for names, allowed in [(['docs/a.md', '.agents/check.md', 'README.md'], True),
                               (['packaging/runtime.md'], False), (['assets/rootfs.img'], False)]:
            with patch.object(ready.state, 'api', return_value={'status': 'ahead',
                    'files': [{'filename': name} for name in names]}):
                self.assertEqual(ready.same_inputs('a' * 40, 'c' * 40), allowed)
        with patch.object(ready.state, 'api', return_value={'status': 'ahead',
                'files': [{'filename': 'docs/hidden.md', 'previous_filename': 'packaging/runtime.md'}]}):
            self.assertFalse(ready.same_inputs('a' * 40, 'c' * 40))

    def test_no_candidate_and_completed_request_allow_bootstrap_promotions(self):
        for selected, lease in [(None, None), ({'channel': 'stable'}, None), (self.selected, None)]:
            with patch.object(ready, 'candidate', return_value=(selected, self.raw)), patch.object(ready.state, 'lease', return_value=lease):
                self.assertTrue(ready.evaluate(self.source)['ready'])

    def test_active_nonstable_selection_blocks_main_promotion(self):
        with patch.object(ready, 'candidate', return_value=({'channel': 'alpha', 'orchestration': {}}, self.raw)), patch.object(ready.state, 'lease', return_value='owned'):
            self.assertFalse(ready.evaluate(self.source)['ready'])

    def test_live_matching_assembly_is_pending_without_accepting_unfinished_bytes(self):
        run = dict(self.run, status='in_progress', conclusion=None)
        with (patch.object(ready.state, 'api', return_value={'workflow_runs': [run]}),
              patch.object(ready, 'candidate', return_value=(self.selected, self.raw)),
              patch.object(ready, 'verified_identity') as verify):
            self.assertEqual(ready.find(self.source, self.selected, self.raw), {'ready': False, 'pending': True, 'run_id': None})
            verify.assert_not_called()

    def test_only_successful_exact_candidate_and_trusted_run_are_accepted(self):
        for run, raw, accepted in [(self.run, self.raw, True),
                                  (dict(self.run, conclusion='failure'), self.raw, False),
                                  (dict(self.run, path='.github/workflows/fake.yml'), self.raw, False),
                                  (self.run, self.raw + b' ', False)]:
            with (patch.object(ready.state, 'api', side_effect=lambda endpoint: {'workflow_runs': [run]} if 'workflows/' in endpoint else run),
                  patch.object(ready, 'candidate', return_value=(self.selected, raw)),
                  patch.object(ready, 'verified_identity', return_value=True)):
                self.assertEqual(ready.find(self.source, self.selected, self.raw)['ready'], accepted)

    def test_small_identity_must_bind_exact_source_selection_and_transport_digest(self):
        value = {
            'schema_version': 1, 'repository': ready.state.REPOSITORY, 'channel': 'stable',
            'version': None, 'tag': None, 'source_commit': self.source, 'workflow_commit': self.source,
            'candidate_sha256': hashlib.sha256(self.raw).hexdigest(), 'request_id': 123}
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.writestr('release-identity.json', json.dumps(value))
            archive.writestr('distribution-notes.md', 'categorized notes')
        data = stream.getvalue()
        small = {'id': 9, 'name': 'candidate-release-identity', 'expired': False,
                 'digest': 'sha256:' + hashlib.sha256(data).hexdigest(),
                 'workflow_run': {'id': 7, 'head_sha': self.source}}
        firmware = dict(small, id=8, name='firmware-candidate')
        with patch.object(ready.state, 'api', return_value={'artifacts': [small, firmware]}), patch.object(ready.subprocess, 'check_output', return_value=data):
            self.assertTrue(ready.verified_identity(self.run, self.selected, self.raw))
            with self.assertRaisesRegex(ValueError, 'another assembly'):
                ready.verified_identity(dict(self.run, head_sha='c' * 40), self.selected, self.raw)
            with self.assertRaisesRegex(ValueError, 'exact candidate bytes'):
                ready.verified_identity(self.run, self.selected, self.raw + b' ')
            small['digest'] = 'sha256:' + '0' * 64
            with self.assertRaisesRegex(ValueError, 'checksum'):
                ready.verified_identity(self.run, self.selected, self.raw)

    def test_attempt_selector_handles_inherited_identity_job_and_latest_firmware_job(self):
        run = dict(self.run, run_attempt=2)
        selected = Mock(side_effect=[{'id': 8}, {'id': 9}])
        with patch.dict(sys.modules, candidate_artifacts=SimpleNamespace(select_artifact=selected)):
            self.assertEqual(ready.assembly_artifacts(run), ({'id': 8}, {'id': 9}))
        self.assertEqual([call.args[2] for call in selected.call_args_list], ['firmware-candidate', 'candidate-release-identity'])
        self.assertTrue(all(call.args[1]['run_attempt'] == 2 for call in selected.call_args_list))
