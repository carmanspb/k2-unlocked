"""Publish exact assembled firmware and feeds without rebuilding or replacing bytes."""

import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import finalization_assets as assets
from verify_trial_inputs import manifest_digest


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def transport():
    return SimpleNamespace(digest=digest, members=lambda archive: {member.filename: member for member in archive.infolist()},
                           read_json=lambda archive, files, name: json.loads(archive.read(files[name])))


class FinalizationAssetTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.inputs = {'schema': 2, 'artifacts': {'apk-feed': {'sha256': 'a' * 64}}}
        self.selection = {'full_firmware': True, 'release_feed': False}
        self.plan = {'selection': self.selection, 'identity': {'version': '1.2.3'}}
        checksum = manifest_digest(self.inputs)
        self.validated = {'schema': 1, 'inputs_sha256': checksum, 'rootfs_sha256': 'b' * 64}
        self.slot = {'layout': 'squashfs-overlay', 'inputs_sha256': checksum,
                     'assembled_rootfs_sha256': 'b' * 64,
                     'rootfs_sha256': hashlib.sha256(b'rootfs').hexdigest()}
        self.inner = {'profile': 'firmware', 'assembly_inputs': self.inputs, 'assembly_inputs_sha256': checksum,
                      'files': {'boot.img': hashlib.sha256(b'boot').hexdigest(), 'rootfs.ext4': self.slot['rootfs_sha256']}}

    def test_previous_firmware_requires_reachable_release_source(self):
        record = {'tag_name': 'v1.2.3', 'created_at': '2026-12-01', 'draft': False,
                  'prerelease': False, 'assets': [{'name': 'k2-unlocked-v1.2.3.zip'}]}
        revision, source = 'a' * 40, 'b' * 40
        provider = SimpleNamespace(github_json=Mock(return_value={'sha': revision}),
                                   release_source_contains=Mock())
        for reachable in (True, False):
            with self.subTest(reachable=reachable), patch.object(
                    assets.subprocess, 'check_output', return_value=json.dumps([[record]])):
                provider.release_source_contains.return_value = reachable
                expected = {'release': record, 'source': revision} if reachable else None
                self.assertEqual(assets.previous_full_release(source, provider), expected)
                provider.release_source_contains.assert_called_with(assets.REPOSITORY, revision, source)

    def archive(self, *, wrong_member=False, updater_name='updater.cpio.gz'):
        firmware = io.BytesIO()
        with zipfile.ZipFile(firmware, 'w') as archive:
            archive.writestr('manifest.json', json.dumps(self.inner))
            archive.writestr('boot.img', b'boot')
            archive.writestr('rootfs.ext4', b'wrong' if wrong_member else b'rootfs')
        data = firmware.getvalue()
        name = 'k2-unlocked-v1.2.3.zip'
        files = {name: data, name + '.sha256': hashlib.sha256(data).hexdigest() + '  ' + name + '\n',
                 'assembly-inputs.json': json.dumps(self.inputs), 'candidate-selection.json': json.dumps(self.selection),
                 'release-identity.json': '{}', 'distribution-notes.md': 'Prepared notes',
                 'rootfs-validation.json': json.dumps(self.validated), 'slot-validation.json': json.dumps(self.slot)}
        if updater_name is not None:
            files[updater_name] = b'RAM updater'
        target = self.root / 'assembly.zip'
        with zipfile.ZipFile(target, 'w') as archive:
            for filename, content in files.items():
                archive.writestr(filename, content)
        return target

    def test_exact_full_firmware_and_receipts_are_staged_without_rebuilding(self):
        source = self.archive()
        destination = assets.stage_root(self.plan, source, self.root / 'assets', b'Combined notes', transport())
        with zipfile.ZipFile(source) as archive:
            self.assertEqual((destination / 'k2-unlocked-v1.2.3.zip').read_bytes(), archive.read('k2-unlocked-v1.2.3.zip'))
        self.assertEqual((destination / 'release-notes.md').read_bytes(), b'Combined notes')
        self.assertEqual({path.name for path in destination.iterdir()}, {
            'k2-unlocked-v1.2.3.zip', 'k2-unlocked-v1.2.3.zip.sha256',
            'assembly-inputs.json', 'release-identity.json', 'release-notes.md', 'updater.cpio.gz',
        })

    def test_ram_updater_bytes_are_published_alongside_firmware(self):
        source = self.archive()
        destination = assets.stage_root(self.plan, source, self.root / 'assets', b'Combined notes', transport())
        self.assertEqual((destination / 'updater.cpio.gz').read_bytes(), b'RAM updater')

    def test_full_firmware_with_obsolete_updater_filename_is_rejected(self):
        source = self.archive(updater_name='installer.cpio.gz')
        with self.assertRaisesRegex(ValueError, r"unexpected=\['installer\.cpio\.gz'\]"):
            assets.stage_root(self.plan, source, self.root / 'assets', b'notes', transport())

    def test_full_firmware_without_ram_updater_is_rejected(self):
        source = self.archive(updater_name=None)
        with self.assertRaisesRegex(ValueError, r"missing=\['updater\.cpio\.gz'\]"):
            assets.stage_root(self.plan, source, self.root / 'assets', b'notes', transport())

    def test_component_only_does_not_stage_or_publish_firmware(self):
        self.selection['full_firmware'] = False
        self.assertIsNone(assets.stage_root(self.plan, Path('unused'), self.root / 'assets', b'notes', transport()))
        self.assertFalse((self.root / 'assets').exists())

    def test_receipt_or_inner_firmware_corruption_is_rejected(self):
        self.slot['inputs_sha256'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'validation receipts'):
            assets.stage_root(self.plan, self.archive(), self.root / 'bad-receipt', b'notes', transport())
        self.slot['inputs_sha256'] = manifest_digest(self.inputs)
        with self.assertRaisesRegex(ValueError, 'member checksum'):
            assets.stage_root(self.plan, self.archive(wrong_member=True), self.root / 'bad-image', b'notes', transport())

    def test_reused_feed_is_never_republished(self):
        self.assertIsNone(assets.stage_feed(self.plan, Path('unused'), {}, self.root / 'feed', b'notes', transport()))

    def test_new_feed_preserves_original_signed_bytes_and_notes(self):
        bundle = self.root / 'signed.tar.gz'
        bundle.write_bytes(b'original signed bytes')
        self.selection.update(release_feed=True, platform={'version': '1.2.3'}, feed={
            'release_tag': 'platform-1.2.3-feed-9', 'bundle_sha256': digest(bundle),
            'source': {'repository': 'carmanspb/k2-unlocked-package-feed'}})
        destination = assets.stage_feed(self.plan, bundle, {'signed': True}, self.root / 'feed', b'notes', transport())
        self.assertEqual((destination / 'apk-feed.tar.gz').read_bytes(), bundle.read_bytes())
        self.assertEqual((destination / 'release-notes.md').read_bytes(), b'notes')
        self.assertEqual((destination / 'apk-feed.tar.gz.sha256').read_text(), digest(bundle) + '  apk-feed.tar.gz\n')
