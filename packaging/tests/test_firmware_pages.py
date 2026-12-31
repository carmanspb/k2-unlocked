"""Exercise Pages with synthetic releases, real signatures and no GitHub credentials."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import firmware_pages as pages


class PagesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.site = self.root / 'pages'
        self.blobs = {}
        self.releases = []

    def release(self, version, draft=False):
        blob = io.BytesIO()
        with zipfile.ZipFile(blob, 'w') as archive:
            archive.writestr('manifest.json', json.dumps({
                'firmware_version': version, 'platform_version': '1.0.0',
                'kernel_release': '6.18-k2', 'profile': 'firmware', 'layout': 'squashfs-overlay',
            }))
        assets = []
        for name, data in [(f'k2-unlocked-v{version}.zip', blob.getvalue()), (pages.UPDATER, b'ram')]:
            number = len(self.blobs)
            self.blobs[number] = data
            assets.append(dict(name=name, id=number, state='uploaded', size=len(data),
                               digest='sha256:' + hashlib.sha256(data).hexdigest()))
        entry = dict(tag_name='v' + version, draft=draft, prerelease='-' in version,
                     assets=assets, body='Changes for ' + version)
        self.releases.append(entry)
        return entry

    def test_skip_drafts_and_manual_releases_without_key(self):
        self.release('4.0.0-beta.1', draft=True)
        self.release('1.0.0')['assets'].pop()
        self.release('2.0.0-alpha.1')['prerelease'] = False
        self.release('2.1.0')['assets'].clear()
        with patch.dict(os.environ, {}, clear=True), patch.object(pages, 'published', return_value=self.releases):
            pages.stage(self.site)
        self.assertFalse(self.site.exists())

    def test_incomplete_release_or_missing_key_stops_deploy(self):
        entry = self.release('1.0.0')
        with patch.dict(os.environ, {}, clear=True), patch.object(pages, 'published', return_value=self.releases):
            with self.assertRaisesRegex(ValueError, 'APK_SIGNING_PRIVATE_KEY'):
                pages.stage(self.site)
        entry['assets'].pop(0)
        with self.assertRaisesRegex(ValueError, 'without its firmware ZIP'):
            pages.select(self.releases, ('stable',))

    def test_stable_pages_notification_is_post_success_and_channel_scoped(self):
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/pages.yml').read_text()
        before, post = workflow.split('      - name: Notify Discord about deployed stable releases', 1)
        self.assertNotIn('DISCORD_RELEASE_WEBHOOK', before)
        self.assertIn("steps.deploy.outcome == 'success'", post)
        self.assertIn('continue-on-error: true', post)
        self.assertIn('--channel stable', post)
        self.assertNotIn('--channel alpha', post)
        self.assertNotIn('--channel beta', post)
        self.assertIn('discord_release.py capture', before)
        self.assertIn('needs: [validate-feeds, publication-check]', before)
        self.assertIn('--check-publication config/release-candidate.json', before)
        self.assertIn('discord_release.py plan', before)
        self.assertLess(before.index('discord_release.py plan'), before.index('uses: actions/deploy-pages@'))

    def test_reject_bad_assets(self):
        asset = self.release('1.0.0')['assets'][1]
        with self.assertRaisesRegex(ValueError, 'Invalid release asset'):
            pages.download(asset, self.root / 'oversize', 2)
        with patch.object(subprocess, 'run', side_effect=lambda *a, stdout, **kw: stdout.write(b'bad')):
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                pages.download(asset, self.root / 'altered', 3)

    def test_publish_only_verified_pairs_for_latest_versions(self):
        for version in ['2.0.0-beta.10', '2.0.0-beta.2', '10.0.0', '9.0.0', '3.0.0-alpha.1']:
            self.release(version)
        self.release('11.0.0', draft=True)
        self.release('3.0.0-beta.1', draft=True)
        self.release('4.0.0-alpha.1', draft=True)
        old = self.release('1.0.0')
        old['assets'][1]['name'] = 'assembly-inputs.json'
        public = self.root / 'key.pub'
        private = subprocess.check_output(['openssl', 'genrsa', '2048'])
        public.write_bytes(subprocess.check_output(['openssl', 'pkey', '-pubout'], input=private))
        real_run = subprocess.run

        def run(args, **kwargs):
            self.assertNotIn('APK_SIGNING_PRIVATE_KEY', os.environ)
            if args[0] == 'gh':
                number = int(args[-1].split('/')[-1])
                kwargs['stdout'].write(self.blobs[number])
                return
            return real_run(args, **kwargs)

        with patch.object(pages, 'published', return_value=self.releases), \
                patch.object(pages, 'read_release_json', return_value={'build': 1}), \
                patch.dict(os.environ, APK_SIGNING_PRIVATE_KEY=private.decode()), \
                patch.object(subprocess, 'run', side_effect=run):
            pages.stage(self.site, public, channels=('stable', 'alpha', 'beta'))
        for channel, version in [('', '10.0.0'), ('beta', '2.0.0-beta.10'), ('alpha', '3.0.0-alpha.1')]:
            raw = self.site / 'firmware' / channel / 'latest.json'
            subprocess.run(['openssl', 'dgst', '-sha256', '-verify', public,
                            '-signature', raw.with_suffix('.json.sig'), raw], check=True)
            result = json.loads(raw.read_bytes())
            self.assertEqual(result['version'], version)
            self.assertEqual(result['notes'], 'Changes for ' + version)
            self.assertEqual(result['assemblies'], {pages.manifest_digest({'build': 1}): '1.0.0'})
        self.assertEqual(len([p for p in self.site.rglob('*') if p.is_file()]), 6)

    def test_pending_draft_blocks_manual_pages_of_its_channel(self):
        self.release('5.9.0')
        self.release('5.9.1')
        self.release('5.9.2-beta.1')
        pending = self.release('5.9.3-beta.1', draft=True)
        with self.assertRaisesRegex(ValueError, 'Publish v5.9.3-beta.1 manually'):
            pages.require_publication(self.releases, ('alpha', 'beta'))
        pages.require_publication(self.releases, ('stable',), 'v5.9.1', 'stable')
        pending['draft'] = False
        pages.require_publication(self.releases, ('alpha', 'beta'), 'v5.9.3-beta.1', 'beta')
        with self.assertRaisesRegex(ValueError, 'another channel'):
            pages.require_publication(self.releases, ('alpha', 'beta'), 'v5.9.3-beta.1', 'alpha')
        with self.assertRaisesRegex(ValueError, 'latest published'):
            pages.require_publication(self.releases, ('alpha', 'beta'), 'v5.9.2-beta.1', 'beta')
        withdrawn = self.release('5.9.4-beta.1', draft=True)
        withdrawn['published_at'] = '2026-12-24T00:00:00Z'
        pages.require_publication(self.releases, ('alpha', 'beta'))
        self.release('5.9.5', draft=True)
        with self.assertRaisesRegex(ValueError, 'Publish v5.9.5 manually'):
            pages.require_publication(self.releases, ('stable',))

    def test_active_selected_release_blocks_pages_before_draft_exists(self):
        candidate = self.root / 'candidate.json'
        candidate.write_text(json.dumps({'channel': 'beta', 'orchestration': {
            'request_id': 42, 'workflow_commit': 'a' * 40}}))
        with patch.object(pages, 'request_reference', return_value='a' * 40), \
                patch.object(pages, 'published') as inventory:
            with self.assertRaisesRegex(ValueError, 'Wait for the selected release request'):
                pages.check_publication(candidate, ('alpha', 'beta'))
            inventory.assert_not_called()
        with patch.object(pages, 'request_reference', return_value=None), \
                patch.object(pages, 'published', return_value=[]):
            pages.check_publication(candidate, ('alpha', 'beta'))

    def test_full_selected_request_requires_exact_published_identity_even_without_draft(self):
        release = self.release('5.9.2-beta.1')
        release['assets'].append({'name': 'release-identity.json'})
        candidate = self.root / 'candidate.json'
        candidate.write_text(json.dumps({'channel': 'beta', 'full_firmware': True,
            'orchestration': {'request_id': 42, 'workflow_commit': 'a' * 40}}))
        identity = {'tag': 'v5.9.2-beta.1', 'channel': 'beta', 'request_id': 42,
                    'candidate_sha256': hashlib.sha256(candidate.read_bytes()).hexdigest()}
        with patch.object(pages, 'request_reference', return_value=None), \
                patch.object(pages, 'published', return_value=self.releases), \
                patch.object(pages, 'read_release_json', return_value=identity):
            pages.check_publication(candidate, ('alpha', 'beta'))
            identity['request_id'] = 41
            with self.assertRaisesRegex(ValueError, 'does not identify the selected release request'):
                pages.check_publication(candidate, ('alpha', 'beta'))

    def test_withdrawn_selected_release_allows_previous_public_firmware(self):
        for channel, suffix in [('stable', ''), ('beta', '-beta.1')]:
            with self.subTest(channel=channel):
                self.releases.clear()
                previous = self.release('5.9.1' + suffix)
                withdrawn = self.release('5.9.2' + suffix, draft=True)
                withdrawn['published_at'] = '2026-12-24T00:00:00Z'
                previous['assets'].append({'name': 'release-identity.json', 'id': 90})
                withdrawn['assets'].append({'name': 'release-identity.json', 'id': 91})
                candidate = self.root / 'candidate.json'
                candidate.write_text(json.dumps({'channel': channel, 'full_firmware': True,
                    'orchestration': {'request_id': 42, 'workflow_commit': 'a' * 40}}))
                selected = {'tag': withdrawn['tag_name'], 'channel': channel, 'request_id': 42,
                            'candidate_sha256': hashlib.sha256(candidate.read_bytes()).hexdigest()}
                identities = {90: dict(selected, tag=previous['tag_name'], request_id=41), 91: selected}
                with patch.object(pages, 'request_reference', return_value=None), \
                        patch.object(pages, 'published', return_value=self.releases), \
                        patch.object(pages, 'read_release_json', side_effect=lambda _, a: identities[a['id']]):
                    pages.check_publication(candidate, (channel,), previous['tag_name'], channel)
                    self.assertEqual(pages.select(self.releases, (channel,))[0][channel][1],
                                     f"k2-unlocked-{previous['tag_name']}.zip")
                    selected['request_id'] = 99
                    with self.assertRaisesRegex(ValueError, 'does not identify the selected release request'):
                        pages.check_publication(candidate, (channel,))
                    selected['request_id'] = 42
                    withdrawn['published_at'] = None
                    with self.assertRaisesRegex(ValueError, 'manually before deploying'):
                        pages.check_publication(candidate, (channel,))

    def test_testing_pages_restage_edited_public_notes_without_changing_artifact_identity(self):
        beta = self.release('5.9.2-beta.1')
        private = subprocess.check_output(['openssl', 'genrsa', '2048'])
        public = self.root / 'key.pub'
        public.write_bytes(subprocess.check_output(['openssl', 'pkey', '-pubout'], input=private))
        def download(asset, path, limit):
            path.write_bytes(self.blobs[asset['id']])
        snapshots = []
        for label, body in [('before', 'Generated notes'), ('after', '# Edited release\n\nIntro\n\n## Summary\n- Reviewed change')]:
            beta['body'] = body
            site = self.root / label
            with patch.object(pages, 'published', return_value=self.releases), \
                    patch.object(pages, 'download', side_effect=download), \
                    patch.dict(os.environ, APK_SIGNING_PRIVATE_KEY=private.decode()):
                pages.stage(site, public, channels=('alpha', 'beta'))
            raw = site / 'firmware/beta/latest.json'
            subprocess.run(['openssl', 'dgst', '-sha256', '-verify', public,
                            '-signature', raw.with_suffix('.json.sig'), raw], check=True)
            record = json.loads(raw.read_bytes())
            self.assertEqual(record.pop('notes'), body)
            self.assertFalse((site / 'firmware/latest.json').exists())
            snapshots.append(record)
        self.assertEqual(snapshots[0], snapshots[1])

    def test_split_pages_publish_only_their_selected_channels(self):
        for version in ('5.6.0', '5.7.0-alpha.1', '5.7.0-beta.2'):
            self.release(version)
        self.release('5.7.0-beta.3', draft=True)
        self.release('5.8.0-alpha.1')['prerelease'] = False
        public = self.root / 'key.pub'
        private = subprocess.check_output(['openssl', 'genrsa', '2048'])
        public.write_bytes(subprocess.check_output(['openssl', 'pkey', '-pubout'], input=private))
        def download(asset, path, limit):
            path.write_bytes(self.blobs[asset['id']])
        for channels, expected in [
            (('stable',), {'latest.json': '5.6.0'}),
            (('alpha', 'beta'), {'alpha/latest.json': '5.7.0-alpha.1',
                                'beta/latest.json': '5.7.0-beta.2'}),
        ]:
            with self.subTest(channels=channels):
                site = self.root / channels[0]
                with patch.object(pages, 'published', return_value=self.releases), \
                        patch.object(pages, 'download', side_effect=download), \
                        patch.dict(os.environ, APK_SIGNING_PRIVATE_KEY=private.decode()):
                    pages.stage(site, public, channels=channels)
                firmware = site / 'firmware'
                actual = {str(path.relative_to(firmware)): json.loads(path.read_bytes())['version']
                          for path in firmware.rglob('latest.json')}
                self.assertEqual(actual, expected)
                self.assertEqual(len(list(firmware.rglob('*.sig'))), len(expected))
                for raw in firmware.rglob('latest.json'):
                    subprocess.run(['openssl', 'dgst', '-sha256', '-verify', public,
                                    '-signature', raw.with_suffix('.json.sig'), raw], check=True)
