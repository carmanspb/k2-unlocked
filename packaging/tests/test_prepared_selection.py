"""Verify source discovery uses trusted handles and historical bootstrap validation."""

import hashlib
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
import prepare_candidate_inputs as inputs


class PreparedSelectionTests(unittest.TestCase):
    def fixture(self, root, channel='stable', *, explicit=False, receipt_branch=None, **changes):
        branch = 'main' if channel == 'stable' else 'develop'
        repository = 'carmanspb/k2-unlocked-fluidd'
        receipt = {'repository': repository, 'workflow': 'prepare-release.yml', 'ref': receipt_branch or branch,
                   'run_id': 123, 'workflow_commit': 'a' * 40}
        run = {'id': 123, 'head_sha': 'a' * 40, 'event': 'workflow_dispatch', 'run_attempt': 2,
               'head_branch': branch, 'path': request.WORKFLOW,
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
                self.assertEqual(descriptor['branch'], 'develop')
                if explicit:
                    descriptor.update(source_branch='develop', selected_source_commit='a' * 40,
                                      workflow_ref='develop', channel=channel)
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

    def test_testing_channel_preserves_native_develop_workflow_and_source(self):
        for channel in ('alpha', 'beta'):
            for explicit in (False, True):
                with self.subTest(channel=channel, explicit=explicit), tempfile.TemporaryDirectory() as directory:
                    result, stable_source, _ = self.fixture(Path(directory) / 'prepared', channel=channel, explicit=explicit)
                    descriptor = result['source']
                    self.assertEqual(descriptor['branch'], 'develop')
                    self.assertEqual((descriptor['workflow_commit'], descriptor['source_commit']), ('a' * 40, 'a' * 40))
                    self.assertEqual('source_branch' in descriptor, explicit)
                    stable_source.assert_not_called()

    def test_wrong_native_channel_branch_is_rejected_before_artifact_reads(self):
        for channel, ref in (('alpha', 'main'), ('beta', 'main'), ('stable', 'develop')):
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as directory:
                root = Path(directory) / 'prepared'
                with self.assertRaisesRegex(ValueError, 'channel branch'):
                    self.fixture(root, channel=channel, receipt_branch=ref)
                self.assertFalse(root.exists())

    def test_platform_assembly_preserves_workflow_branch_and_verified_payload_source(self):
        # Testing Platform preparation stays on develop. Assembly and
        # publication continue to bind the native workflow and source SHA.
        class Unavailable(ValueError):
            pass

        files = {name: name.encode() for name in inputs.PLATFORM_ASSETS.values()}
        checksums = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
        source = {'branch': 'develop', 'source_commit': 'd' * 40,
                  'workflow_commit': 'd' * 40, 'workflow': inputs.PREPARE_WORKFLOW}
        for channel in ('alpha', 'beta'):
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                selection = {'version': '2.0.7-' + channel + '.1', 'source': source}
                manifest = {'schema': 1, 'platform_version': selection['version'],
                            'source_revision': source['source_commit'], 'files': checksums}

                def download(descriptor, project, path):
                    self.assertEqual(descriptor, source)
                    with zipfile.ZipFile(path, 'w') as archive:
                        for name, data in files.items():
                            archive.writestr(name, data)
                        archive.writestr('distribution-assets.json', json.dumps(manifest))
                    return path

                transport = SimpleNamespace(download_candidate=download, CandidateUnavailable=Unavailable,
                    members=lambda archive: {item.filename: item for item in archive.infolist()},
                    read_json=lambda archive, members, name: json.loads(archive.read(name)))
                expected = {role: {'repository': inputs.PLATFORM, 'branch': source['branch'],
                                   'revision': source['source_commit'], 'filename': name,
                                   'sha256': checksums[name]} for role, name in inputs.PLATFORM_ASSETS.items()}
                self.assertEqual(inputs.platform_inputs(selection, root, transport, channel), expected)
                with self.assertRaisesRegex(ValueError, 'selected channel branch'):
                    inputs.platform_inputs({'version': '2.0.7', 'source': source}, root, transport, 'stable')

                recovered = root / 'recovered'
                recovered.mkdir()
                (recovered / 'apk-feed.tar.gz').write_bytes(b'feed')
                def staged(selection, durable, destination, **kwargs):
                    destination.mkdir()
                    for name, data in files.items():
                        (destination / name).write_bytes(data)
                    return manifest
                module = SimpleNamespace(materialize_platform=Mock(), load_staged_platform=staged)
                with (patch.dict(sys.modules, {'materialize_platform_baseline': module}),
                      patch.object(inputs, 'platform_inputs', side_effect=Unavailable('expired')),
                      patch.object(inputs.apk_feed, 'unpack', return_value={}),
                      patch.object(inputs.apk_feed, 'verify_signatures')):
                    result = inputs.reusable_platform_inputs({'platform': selection,
                        'feed': {'bundle_sha256': 'b' * 64}}, recovered, transport, channel,
                        {'signing_key_sha256': 'c' * 64})
                self.assertEqual(result, expected)

    def test_wrong_event_branch_or_workflow_cannot_reach_bootstrap_or_artifact_reads(self):
        for changes in [{'event': 'pull_request'}, {'head_branch': 'develop'}, {'path': '.github/workflows/other.yml'}]:
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaisesRegex(ValueError, 'source changed'):
                    self.fixture(root / 'prepared', **changes)
                self.assertFalse((root / 'prepared').exists())
