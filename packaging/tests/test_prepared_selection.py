"""Verify source discovery uses trusted handles and historical bootstrap validation."""

import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_request as request


class PreparedSelectionTests(unittest.TestCase):
    def fixture(self, root, channel='stable', **changes):
        repository = 'carmanspb/k2-unlocked-fluidd'
        receipt = {'repository': repository, 'workflow': 'prepare-release.yml', 'ref': 'main',
                   'run_id': 123, 'workflow_commit': 'a' * 40}
        run = {'id': 123, 'head_sha': 'a' * 40, 'event': 'workflow_dispatch', 'run_attempt': 2,
               'head_branch': 'main', 'path': request.WORKFLOW,
               'head_repository': {'full_name': repository}, **changes}
        project = {'repository': repository, 'package': 'k2-unlocked-fluidd'}
        selected = Mock(return_value={'id': 456, 'digest': 'sha256:' + 'b' * 64})
        source = Mock(return_value='a' * 40)
        def download(source, project, path):
            path.parent.mkdir(parents=True)
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('component-manifest.json', json.dumps({'release_required': False}))
                archive.writestr('release-metadata.json', json.dumps({'requires': []}))
            return path
        packages = {'k2-unlocked-fluidd': {'version': '1.0.0', 'sha256': 'c' * 64}}
        def prepare_descriptor(descriptor, project, path, actual_channel):
            self.assertEqual(actual_channel, channel)
            if channel == 'stable':
                descriptor['source_commit'] = source(repository, descriptor['workflow_commit'], historical_bootstrap=True)
            else:
                self.assertEqual(descriptor['branch'], 'main')
                descriptor.update(source_branch='develop', source_commit='d' * 40,
                                  selected_source_commit='d' * 40, workflow_ref='main', channel=channel)
            return descriptor, download(descriptor, project, path)
        transport = SimpleNamespace(github_json=lambda repo, endpoint: run, stable_source=source,
            download_prepared_candidate=prepare_descriptor, members=lambda archive: {item.filename: item for item in archive.infolist()},
            read_json=lambda archive, files, name: json.loads(archive.read(name)),
            validate_manifest=lambda *args: packages)
        module = SimpleNamespace(select_artifact=selected, EMITTING_JOBS={'component-candidate': 'shared emitter contract'})
        with patch.dict(sys.modules, {'candidate_artifacts': module}):
            result = request.prepared(repository, receipt, project, root, transport, channel)
        return result, source, selected

    def test_bootstrap_identity_survives_later_branch_advances_through_the_guarded_api(self):
        with tempfile.TemporaryDirectory() as directory:
            result, source, selected = self.fixture(Path(directory) / 'prepared')
        source.assert_called_once_with('carmanspb/k2-unlocked-fluidd', 'a' * 40, historical_bootstrap=True)
        self.assertEqual(result['source']['source_commit'], 'a' * 40)
        self.assertEqual(result['source']['run_attempt'], 2)
        self.assertEqual(result['source']['artifact_id'], 456)
        self.assertEqual(selected.call_args.args[3], 'shared emitter contract')
        self.assertFalse(result['release_required'])

    def test_testing_channel_uses_verified_native_source_not_main_workflow_sha(self):
        for channel in ('alpha', 'beta'):
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as directory:
                result, stable_source, _ = self.fixture(Path(directory) / 'prepared', channel=channel)
                descriptor = result['source']
                self.assertEqual((descriptor['branch'], descriptor['source_branch']), ('main', 'develop'))
                self.assertEqual((descriptor['workflow_commit'], descriptor['source_commit']), ('a' * 40, 'd' * 40))
                self.assertEqual(descriptor['channel'], channel)
                stable_source.assert_not_called()

    def test_wrong_event_branch_or_workflow_cannot_reach_bootstrap_or_artifact_reads(self):
        for changes in [{'event': 'pull_request'}, {'head_branch': 'develop'}, {'path': '.github/workflows/other.yml'}]:
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaisesRegex(ValueError, 'source changed'):
                    self.fixture(root / 'prepared', **changes)
                self.assertFalse((root / 'prepared').exists())
