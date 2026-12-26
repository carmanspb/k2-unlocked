import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shlex
import stat
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SETUP = runpy.run_path(str(ROOT / 'installer/setup.py'))


class OwnerSetup(unittest.TestCase):
    def release(self, **changes):
        tag = 'v1.2.3'
        names = ['k2-unlocked-' + tag + '.zip', 'k2-unlocked-' + tag + '.zip.sha256']
        value = dict(tag_name=tag, draft=False, prerelease=False, assets=[
            dict(name=name, browser_download_url='https://github.com/carmanspb/k2-unlocked/releases/download/' + tag + '/' + name)
            for name in names])
        value.update(changes)
        return value

    def archive(self, extra=None, profile='firmware'):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            for name in SETUP['REQUIRED']:
                archive.writestr(name, json.dumps(dict(profile=profile, schema=1)) if name == 'manifest.json' else 'fixture')
            archive.writestr('licenses/', '')
            archive.writestr('licenses/LICENSE', 'fixture')
            if extra:
                archive.writestr(*extra)
        return data.getvalue()

    def test_default_staging_uses_data_partition_from_any_working_directory(self):
        self.assertEqual(SETUP['DEFAULT_DIRECTORY'], Path('/mnt/UDISK/k2-unlocked/installation/package'))
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'data' / 'firmware'
            selected = []
            with patch.dict(SETUP['main'].__globals__, DEFAULT_DIRECTORY=destination), \
                    patch('sys.argv', ['setup.py']), patch('os.geteuid', return_value=0), \
                    patch('os.umask'), patch.dict(SETUP['main'].__globals__, check_stock_target=lambda: None, prepare=lambda path, tag: selected.append((path, tag))):
                SETUP['main']()
            self.assertEqual(selected, [(destination, None)])
            self.assertEqual(destination.parent.stat().st_mode & 0o777, 0o700)
            self.assertFalse(destination.exists())

    def test_documented_entrypoint_preserves_prior_package_launcher_and_receipt(self):
        page = (ROOT / 'site/content/get-k2-unlocked/02-install.md').read_text()
        step = page.split('## Step 1. Download the firmware', 1)[1].split('## Step 2.', 1)[0]
        code = shlex.split(next(line.strip() for line in step.splitlines() if 'python3 -c' in line))[2]
        source = (ROOT / 'installer/setup.py').read_bytes()
        load = runpy.run_path
        uid = os.geteuid()
        for phase, package_exists, old_launcher, allowed in (
                ('installed', True, b'old release launcher', False),
                ('cleaning', False, b'old release launcher', False),
                ('preparing', True, None, False),
                ('cleaning', False, None, False),
                ('cleaned', False, b'old release launcher', True),
                ('cleaned', False, None, True),
                (None, True, b'previous download only', False),
                (None, False, None, True)):
            with self.subTest(phase=phase, package=package_exists, launcher=old_launcher), \
                    tempfile.TemporaryDirectory() as folder:
                workspace = Path(folder) / 'installation'
                workspace.mkdir(mode=0o700)
                destination = workspace / 'package'
                receipt = Path(folder) / 'receipt.json'
                launcher = workspace / 'setup.py'
                if package_exists:
                    destination.mkdir()
                    (destination / 'manifest.json').write_bytes(b'previous manifest')
                if old_launcher is not None:
                    launcher.write_bytes(old_launcher)
                    launcher.chmod(0o600)
                if phase is not None:
                    receipt.write_text(json.dumps({'schema': 1, 'phase': phase}))
                    receipt.chmod(0o600)
                original_receipt = receipt.read_bytes() if receipt.exists() else None
                selected = []
                downloaded = []

                def retrieve(url, name):
                    self.assertEqual(url, 'https://raw.githubusercontent.com/carmanspb/k2-unlocked/main/installer/setup.py')
                    path = Path(name)
                    self.assertNotEqual(path, launcher)
                    self.assertNotIn(workspace, path.parents)
                    path.write_bytes(source)
                    downloaded.append(path)

                def execute(name, *, run_name):
                    self.assertEqual(run_name, '__main__')
                    fixture = load(name)
                    with patch.dict(fixture['main'].__globals__, DEFAULT_DIRECTORY=destination,
                                    INSTALLATION_RECEIPT=receipt, check_stock_target=lambda: None,
                                    prepare=lambda path, tag: selected.append((path, tag))), \
                            patch('sys.argv', [name]), patch('os.geteuid', side_effect=[0] + [uid] * 10), \
                            patch('os.umask'):
                        fixture['main']()

                with patch('urllib.request.urlretrieve', side_effect=retrieve), \
                        patch('runpy.run_path', side_effect=execute), patch('sys.stderr', io.StringIO()) as error:
                    scope = {}
                    try:
                        if allowed:
                            exec(code, scope)
                        else:
                            with self.assertRaises(SystemExit) as stopped:
                                exec(code, scope)
                            self.assertEqual(stopped.exception.code, 1)
                            self.assertIn('Previous installation files or recovery state remain', error.getvalue())
                    finally:
                        # Emulate interpreter exit when unittest retains the traceback.
                        scope['f'].close()
                self.assertEqual(len(downloaded), 1)
                self.assertFalse(downloaded[0].exists())
                self.assertEqual(selected, [(destination, None)] if allowed else [])
                self.assertEqual(receipt.read_bytes() if receipt.exists() else None, original_receipt)
                if package_exists:
                    self.assertEqual((destination / 'manifest.json').read_bytes(), b'previous manifest')
                if old_launcher is not None:
                    self.assertEqual(launcher.read_bytes(), old_launcher)
                elif allowed:
                    self.assertEqual(launcher.read_bytes(), source)
                else:
                    self.assertFalse(launcher.exists())

    def test_release_option_passes_exact_tag_to_setup(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'firmware'
            selected = []
            with patch('sys.argv', ['setup.py', '--directory', str(destination), '--release', 'v0.1.0-alpha.1']), \
                    patch('os.geteuid', return_value=0), \
                    patch.dict(SETUP['main'].__globals__, check_stock_target=lambda: None, prepare=lambda path, tag: selected.append((path, tag))):
                SETUP['main']()
            self.assertEqual(selected, [(destination, 'v0.1.0-alpha.1')])

    def test_only_public_stable_releases_are_accepted(self):
        self.assertEqual(SETUP['stable_assets'](self.release())[0], 'v1.2.3')
        for change in (dict(draft=True), dict(prerelease=True), dict(tag_name='v1.2.3-alpha.1'),
                       dict(assets=[]), dict(draft=None)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                SETUP['stable_assets'](self.release(**change))
        release = self.release()
        release['assets'][0]['browser_download_url'] = 'https://example.org/firmware.zip'
        with self.assertRaises(ValueError):
            SETUP['stable_assets'](release)

    def test_exact_published_prerelease_uses_matching_assets(self):
        tag = 'v0.1.0-alpha.1'
        names = ['k2-unlocked-' + tag + '.zip', 'k2-unlocked-' + tag + '.zip.sha256']
        release = self.release(tag_name=tag, prerelease=True, assets=[
            dict(name=name, browser_download_url='https://github.com/carmanspb/k2-unlocked/releases/download/' + tag + '/' + name)
            for name in names])
        self.assertEqual(SETUP['stable_assets'](release, tag)[0], tag)
        with self.assertRaisesRegex(ValueError, 'requested tag'):
            SETUP['stable_assets'](release, 'v0.1.0-alpha.2')
        with self.assertRaisesRegex(ValueError, 'requested tag'):
            SETUP['stable_assets'](dict(release, draft=True), tag)
        with self.assertRaisesRegex(ValueError, 'expected firmware'):
            SETUP['stable_assets'](dict(release, assets=[]), tag)

    def test_exact_release_downloads_by_tag_and_verifies_archive(self):
        tag = 'v0.1.0-alpha.1'
        name = 'k2-unlocked-' + tag + '.zip'
        archive = self.archive()
        release = self.release(tag_name=tag, prerelease=True, assets=[
            dict(name=filename, browser_download_url='https://github.com/carmanspb/k2-unlocked/releases/download/' + tag + '/' + filename)
            for filename in (name, name + '.sha256')])
        seen = []

        def fetch(url, target, limit):
            seen.append(url)
            if url == SETUP['RELEASES'] + tag:
                data = json.dumps(release).encode()
            elif url.endswith('.sha256'):
                data = (hashlib.sha256(archive).hexdigest() + '  ' + name + '\n').encode()
            else:
                data = archive
            target.write_bytes(data)
            return hashlib.sha256(data).hexdigest()

        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'firmware'
            with patch.dict(SETUP['prepare'].__globals__, fetch=fetch):
                SETUP['prepare'](destination, tag)
            self.assertEqual(seen, [SETUP['RELEASES'] + tag,
                                    'https://github.com/carmanspb/k2-unlocked/releases/download/' + tag + '/' + name,
                                    'https://github.com/carmanspb/k2-unlocked/releases/download/' + tag + '/' + name + '.sha256'])
            self.assertEqual(set(p.name for p in destination.iterdir()), SETUP['REQUIRED'] | {'licenses'})

    def test_missing_exact_release_leaves_no_download_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(SETUP['prepare'].__globals__, fetch=lambda *_: (_ for _ in ()).throw(HTTPError('', 404, '', {}, None))):
                with self.assertRaisesRegex(ValueError, 'Published firmware release v0.1.0-alpha.1 was not found'):
                    SETUP['prepare'](Path(folder) / 'firmware', 'v0.1.0-alpha.1')
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_download_is_verified_and_unpacked_privately(self):
        archive = self.archive()
        def fetch(url, target, limit):
            if url == SETUP['LATEST']:
                data = json.dumps(self.release()).encode()
            elif url.endswith('.sha256'):
                data = (hashlib.sha256(archive).hexdigest() + '  k2-unlocked-v1.2.3.zip\n').encode()
            else:
                data = archive
            target.write_bytes(data)
            return hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'firmware'
            with patch.dict(SETUP['prepare'].__globals__, fetch=fetch):
                SETUP['prepare'](destination)
            self.assertEqual(set(p.name for p in destination.iterdir()), SETUP['REQUIRED'] | {'licenses'})
            self.assertEqual((destination / 'boot.img').stat().st_mode & 0o777, 0o600)
            self.assertEqual(list(Path(folder).iterdir()), [destination])

    def test_missing_stable_release_leaves_no_download_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(SETUP['prepare'].__globals__, fetch=lambda *_: (_ for _ in ()).throw(HTTPError('', 404, '', {}, None))):
                with self.assertRaisesRegex(ValueError, 'No public stable'):
                    SETUP['prepare'](Path(folder) / 'firmware')
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_existing_folder_is_preserved_without_network_access(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(SETUP['prepare'].__globals__, fetch=lambda *_: self.fail('unexpected download')):
                with self.assertRaisesRegex(ValueError, 'already exists'):
                    SETUP['prepare'](Path(folder))

    def test_download_requires_https_and_enforces_size_limit(self):
        fetch = SETUP['fetch']
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'download'
            with self.assertRaisesRegex(ValueError, 'HTTPS'):
                fetch('http://example.org/file', target, 10)
            for address, limit, message in (('http://example.org/file', 10, 'HTTPS'),
                                             ('https://example.org/file', 3, 'size limit')):
                response = io.BytesIO(b'oversized')
                response.geturl = lambda: address
                with patch.dict(fetch.__globals__, urlopen=lambda *_args, **_kwargs: response):
                    with self.assertRaisesRegex(ValueError, message):
                        fetch('https://example.org/file', target, limit)
                target.unlink(missing_ok=True)

    def test_corrupt_checksum_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            checksum = Path(folder) / 'checksum'
            checksum.write_text('0' * 64 + '  firmware.zip\n')
            with self.assertRaisesRegex(ValueError, 'checksum does not match'):
                SETUP['verify_checksum'](checksum, 'firmware.zip', '1' * 64)

    def test_unsafe_archives_and_platform_only_images_are_rejected(self):
        link = zipfile.ZipInfo('licenses/link')
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for extra in (('../outside', 'bad'), ('/outside', 'bad'), (link, '/tmp/outside'),
                      ('boot.img', 'duplicate')):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as folder:
                archive = Path(folder) / 'firmware.zip'
                archive.write_bytes(self.archive(extra))
                with self.assertRaises(ValueError):
                    SETUP['unpack'](archive, Path(folder) / 'unpacked')
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'firmware.zip'
            archive.write_bytes(self.archive(profile='minimal-linux'))
            with self.assertRaisesRegex(ValueError, 'not a full'):
                SETUP['unpack'](archive, Path(folder) / 'unpacked')


class StockFirmwareGate(unittest.TestCase):
    def test_reject_before_creating_directories_or_downloading(self):
        cases = [('F021', '1.1.8.9'), ('F012', '1.1.8.2'), ('F008', '1.1.5.4'),
                 ('F012', 'unknown'), ('F008\nmodel = F021', '1.1.8.9')]
        for model, version in cases:
            with self.subTest(model=model, version=version), patch('sys.argv', ['setup.py']), \
                    patch('os.geteuid', return_value=0), patch('sys.stderr', io.StringIO()), \
                    patch('subprocess.check_output', side_effect=['model = ' + model, version]), \
                    patch.object(Path, 'mkdir') as mkdir, patch('urllib.request.urlopen') as download, \
                    patch('sys.stdout', io.StringIO()) as output, \
                    patch.object(SETUP['Stock'], 'command', side_effect=OSError('secret-path-fixture')), \
                    self.assertRaises(SystemExit) as stopped:
                SETUP['main']()
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn('Hardware report only (installation blocked)', output.getvalue())
            self.assertIn('printer_compatibility.yml', output.getvalue())
            self.assertNotIn('secret-path-fixture', output.getvalue())
            mkdir.assert_not_called()
            download.assert_not_called()

    def test_supported_versions(self):
        for model, version in [('F008', 'V1.1.5.5'), ('F012', '1.1.8.3'), ('F012', '1.1.9')]:
            with patch('subprocess.check_output', side_effect=['[sst] model = ' + model, version]):
                SETUP['check_stock_target']()

    def test_report_without_setup(self):
        with patch('sys.argv', ['setup.py', '--hardware-report']), patch('os.geteuid', return_value=0), \
                patch('sys.stdout', io.StringIO()) as output, patch.object(Path, 'mkdir') as mkdir, \
                patch.object(SETUP['Stock'], 'command', side_effect=[
                    'model = F012', 'board = CR0CN200400C10', 'struct_ver = 0', '1.1.7.1']), \
                patch.dict(SETUP['main'].__globals__, prepare=self.fail, check_stock_target=self.fail):
            SETUP['main']()
        mkdir.assert_not_called()
        self.assertIn('Result: Hardware report only', output.getvalue())
        self.assertIn('model: F012', output.getvalue())
        self.assertIn('Creality firmware: 1.1.7.1', output.getvalue())
