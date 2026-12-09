"""Verify candidate firmware uses the selected CI payloads and approved feed."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare_candidate_inputs as candidate_inputs


def sha(data):
    return hashlib.sha256(data).hexdigest()


class CandidateInputs(unittest.TestCase):
    def test_candidate_assembly_needs_no_published_platform_release(self):
        files = {name: name.encode() for name in candidate_inputs.PLATFORM_ASSETS.values()}
        manifest = {'schema': 1, 'platform_version': '1.2.0-beta.1', 'source_revision': 'a' * 40,
                    'files': {name: sha(data) for name, data in files.items()}}
        files['distribution-assets.json'] = json.dumps(manifest).encode()
        bundle = b'signed candidate feed'
        source = {'branch': 'develop', 'workflow': candidate_inputs.PREPARE_WORKFLOW,
                  'source_commit': 'a' * 40}
        candidate = {'schema_version': 1, 'channel': 'beta', 'version': '2.0.0-beta.1', 'full_firmware': True,
                     'platform': {'version': '1.2.0-beta.1', 'source': source},
                     'feed': {'release_tag': 'platform-1.2.0-beta.1-feed-9',
                              'bundle_sha256': sha(bundle), 'source': {**source, 'source_commit': 'b' * 40}}}
        registry = {'channels': {}, 'prerelease_channels': {'beta': {'1': {'release_tag': candidate['feed']['release_tag'], 'sha256': sha(bundle)}}}}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            downloads = []
            def download(source, project, destination):
                downloads.append(project['repository'])
                payload = files if project['repository'] == candidate_inputs.PLATFORM else {'apk-feed.tar.gz': bundle}
                with zipfile.ZipFile(destination, 'w') as archive:
                    for name, data in payload.items():
                        archive.writestr(name, data)
                return destination
            transport = SimpleNamespace(download_candidate=download,
                members=lambda archive: {info.filename: info for info in archive.infolist()},
                read_json=lambda archive, entries, name: json.loads(archive.read(name)))
            with patch.object(candidate_inputs.apk_feed, 'load_registry', return_value=registry), \
                    patch.object(candidate_inputs, 'release') as published:
                result = candidate_inputs.prepare(candidate, root / 'artifacts', root / 'inputs.json', transport)
            published.assert_not_called()
            self.assertEqual(result['schema'], 2)
            self.assertEqual((root / 'artifacts/rootfs.tar').read_bytes(), b'rootfs.tar')
            self.assertEqual((root / 'artifacts/apk-feed.tar.gz').read_bytes(), bundle)
            self.assertEqual(result['artifacts']['platform']['branch'], 'develop')
            self.assertEqual(len(downloads), 2)

    def test_rejects_channel_version_mismatch_before_download(self):
        with self.assertRaisesRegex(ValueError, 'differs from release channel'):
            candidate_inputs.prepare({'schema_version': 1, 'channel': 'alpha', 'version': '1.2.0-beta.1'},
                                     Path('unused'), Path('unused.json'), None)

    def test_rejects_unreviewed_feed_before_download(self):
        candidate = {'schema_version': 1, 'channel': 'stable', 'version': '1.2.0', 'full_firmware': False,
                     'platform': {'version': '1.0.0'},
                     'feed': {'release_tag': 'platform-1.0.0-feed-2', 'bundle_sha256': '1' * 64}}
        with patch.object(candidate_inputs.apk_feed, 'load_registry', return_value={'channels': {}}):
            with self.assertRaisesRegex(ValueError, 'reviewed APK registry'):
                candidate_inputs.prepare(candidate, Path('unused'), Path('unused.json'), None)

    def test_rejects_wrong_platform_manifest_version(self):
        with self.assertRaisesRegex(ValueError, 'differs from selected candidate'):
            candidate_inputs.validate_platform_manifest({'schema': 1, 'platform_version': '1.0.0'},
                                                        '2.0.0-beta.1', 'a' * 40)

    def test_rejects_wrong_platform_channel_branch(self):
        with self.assertRaisesRegex(ValueError, 'selected channel branch'):
            candidate_inputs.platform_inputs({'version': '1.0.0-alpha.1', 'source': {
                'branch': 'main', 'workflow': candidate_inputs.PREPARE_WORKFLOW}}, Path('unused'), None, 'alpha')


class StagedCandidateInputs(unittest.TestCase):
    def staged(self, root, *, corrupt=False, request_change=False):
        from types import SimpleNamespace
        candidate = {'schema_version': 1, 'channel': 'alpha', 'full_firmware': False,
                     'platform': {'version': '1.0.0'}, 'feed': {'bundle_sha256': 'a' * 64}}
        files = {name: name.encode() for name in candidate_inputs.PLATFORM_ASSETS.values()}
        files['apk-feed.tar.gz'] = b'signed-feed'
        roles = {**candidate_inputs.PLATFORM_ASSETS, 'apk-feed': 'apk-feed.tar.gz'}
        manifest = {'schema': 2, 'artifacts': {role: {
            'repository': 'carmanspb/k2-unlocked-package-feed' if role == 'apk-feed' else candidate_inputs.PLATFORM,
            'branch': 'main', 'revision': 'a' * 40, 'filename': name, 'sha256': sha(files[name])}
            for role, name in roles.items()}}
        files['assembly-inputs.json'] = json.dumps(manifest).encode()
        files['candidate-request.json'] = json.dumps({**candidate, **({'channel': 'beta'} if request_change else {})}).encode()
        if corrupt:
            files['rootfs.tar'] = b'wrong payload'
        def download(source, project, path, **kwargs):
            self.assertEqual(kwargs, {'control_policy': 'proposal', 'wait_timeout': 180})
            with zipfile.ZipFile(path, 'w') as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
            return path
        transport = SimpleNamespace(download_candidate=download, ROOT_PREPARED_INPUTS='proposal',
            members=lambda archive: {item.filename: item for item in archive.infolist()},
            read_json=lambda archive, entries, name: json.loads(archive.read(name)))
        candidate['prepared_inputs'] = {'repository': 'carmanspb/k2-unlocked',
            'workflow': '.github/workflows/propose-release-candidate.yml'}
        return candidate_inputs.prepare(candidate, root / 'artifacts', root / 'inputs.json', transport)

    def test_develop_uses_complete_verified_inputs_without_cross_repository_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = self.staged(root)
            self.assertEqual(result['schema'], 2)
            self.assertEqual((root / 'artifacts/apk-feed.tar.gz').read_bytes(), b'signed-feed')

    def test_corrupt_or_different_request_is_rejected_before_any_inputs_are_installed(self):
        for option in ['corrupt', 'request_change']:
            with self.subTest(option=option), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaises(ValueError):
                    self.staged(root, **{option: True})
                self.assertFalse((root / 'artifacts').exists())
                self.assertFalse((root / 'inputs.json').exists())


class ReusedStablePlatformInputs(unittest.TestCase):
    def test_alpha_and_beta_can_reuse_stable_platform_collected_on_either_branch(self):
        files = {name: name.encode() for name in candidate_inputs.PLATFORM_ASSETS.values()}
        manifest = {'schema': 1, 'platform_version': '1.0.0', 'source_revision': 'a' * 40,
                    'files': {name: sha(value) for name, value in files.items()}}
        def download(source, project, path):
            with zipfile.ZipFile(path, 'w') as archive:
                for name, value in files.items():
                    archive.writestr(name, value)
                archive.writestr('distribution-assets.json', json.dumps(manifest))
            return path
        transport = SimpleNamespace(download_candidate=download,
            members=lambda archive: {item.filename: item for item in archive.infolist()},
            read_json=lambda archive, entries, name: json.loads(archive.read(name)))
        for channel in ['alpha', 'beta']:
            for branch in ['main', 'develop']:
                with self.subTest(channel=channel, branch=branch), tempfile.TemporaryDirectory() as directory:
                    source = {'branch': branch, 'workflow': candidate_inputs.PREPARE_WORKFLOW, 'source_commit': 'a' * 40}
                    result = candidate_inputs.platform_inputs({'version': '1.0.0', 'source': source}, Path(directory), transport, channel)
                    self.assertEqual(result['platform']['branch'], branch)
                    self.assertEqual(result['platform']['sha256'], sha(files['rootfs.tar']))

    def test_stable_rejects_prerelease_even_if_release_flags_are_wrong(self):
        with self.assertRaisesRegex(ValueError, 'requires a stable Platform'):
            candidate_inputs.platform_inputs({'version': '1.0.0-alpha.1', 'release_tag': 'v1.0.0-alpha.1'},
                                             Path('unused'), None, 'stable')


class DurablePlatformRecovery(unittest.TestCase):
    class Unavailable(ValueError):
        pass

    def recover(self, root, failure=None, invalid_signature=False):
        import os
        import shutil
        files = {name: name.encode() for name in candidate_inputs.PLATFORM_ASSETS.values()}
        selected = {'version': '1.0.0', 'source': {'source_commit': 'a' * 40, 'branch': 'main'}}
        manifest = {'schema': 1, 'platform_version': '1.0.0', 'source_revision': 'a' * 40,
                    'files': {name: sha(value) for name, value in files.items()}}
        authority = {'platform_version': '1.0.0', 'platform_rootfs_sha256': sha(files['rootfs.tar'])}
        (root / 'apk-feed.tar.gz').write_bytes(b'approved signed feed')
        candidate = {'platform': selected, 'feed': {'bundle_sha256': sha(b'approved signed feed')}}
        calls = []
        def materialize(platform, approved, destination):
            calls.append('materialize')
            self.assertEqual(platform, selected)
            self.assertEqual(approved, authority)
            self.assertEqual(os.environ['GH_TOKEN'], 'platform-draft-fixture')
            signatures.assert_called_once()
            destination.mkdir()
            for name, value in files.items():
                (destination / name).write_bytes(value)
        def staged(platform, source, destination, **kwargs):
            self.assertEqual(kwargs, {'approved_signed_manifest': authority})
            shutil.copytree(source, destination)
            return manifest
        module = SimpleNamespace(materialize_platform=materialize, load_staged_platform=staged)
        transport = SimpleNamespace(CandidateUnavailable=self.Unavailable)
        with patch.dict(sys.modules, {'materialize_platform_baseline': module}), \
                patch.dict(os.environ, {'GH_TOKEN': 'source-read-fixture', 'PLATFORM_TOKEN': 'platform-draft-fixture'}), \
                patch.object(candidate_inputs, 'platform_inputs', side_effect=failure or self.Unavailable('expired')), \
                patch.object(candidate_inputs.apk_feed, 'unpack', return_value=authority), \
                patch.object(candidate_inputs.apk_feed, 'verify_signatures', side_effect=ValueError('invalid signature') if invalid_signature else None) as signatures:
            result = candidate_inputs.reusable_platform_inputs(candidate, root, transport, 'alpha', {'signing_key_sha256': 'f' * 64})
            self.assertEqual(os.environ['GH_TOKEN'], 'source-read-fixture')
        return result, calls

    def test_expired_source_recovers_complete_assets_only_after_signed_authority_is_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result, calls = self.recover(root)
            self.assertEqual(calls, ['materialize'])
            self.assertEqual(set(result), set(candidate_inputs.PLATFORM_ASSETS))
            for record in result.values():
                self.assertEqual(sha((root / record['filename']).read_bytes()), record['sha256'])

    def test_invalid_signature_cannot_authorize_durable_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, 'invalid signature'):
                self.recover(root, invalid_signature=True)
            self.assertFalse((root / 'rootfs.tar').exists())

    def test_forbidden_reads_do_not_trigger_release_fallback(self):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(subprocess.CalledProcessError):
                self.recover(root, failure=subprocess.CalledProcessError(1, ['gh'], stderr='HTTP 403'))
            self.assertFalse((root / 'rootfs.tar').exists())
