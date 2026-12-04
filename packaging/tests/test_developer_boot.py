import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1]


@unittest.skipUnless(all(shutil.which(tool) for tool in ('debugfs', 'mke2fs', 'e2fsck')),
                     'requires e2fsprogs')
class DeveloperBootTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.image = self.root / 'base.ext4'
        with self.image.open('wb') as stream:
            stream.truncate(16 * 1024 * 1024)
        base_tree = self.root / 'seed'
        (base_tree / 'etc').mkdir(parents=True)
        subprocess.run(['mke2fs', '-q', '-t', 'ext4', '-F', '-d', str(base_tree),
                        str(self.image)], check=True)
        self.base = self.root / 'base.zip'
        self.output = self.root / 'output.zip'
        self.overlay = self.root / 'overlay'
        self.overlay.mkdir()
        boot = b'ANDROID! test'
        self.stager = b'# trial stager fixture\n'
        self.manifest = {
            'schema': 1,
            'profile': 'minimal-linux',
            'files': {
                'boot.img': hashlib.sha256(boot).hexdigest(),
                'rootfs.ext4': hashlib.sha256(self.image.read_bytes()).hexdigest(),
            },
        }
        with zipfile.ZipFile(self.base, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('boot.img', boot)
            archive.write(self.image, 'rootfs.ext4')
            archive.writestr('minimal-image.json', json.dumps(self.manifest))
            archive.writestr('stage-once.py', self.stager)

    def assemble(self):
        return subprocess.run([
            sys.executable, str(SCRIPTS / 'assemble_developer_boot.py'),
            '--base', str(self.base), '--overlay', str(self.overlay),
            '--output', str(self.output),
        ], capture_output=True, text=True)

    def test_preserves_bundle_and_installs_overlay(self):
        destination = self.overlay / 'etc/k2-unlocked'
        destination.mkdir(parents=True)
        (destination / 'sample').write_text('firmware fixture\n')
        result = self.assemble()
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(self.output) as archive:
            manifest_bytes = archive.read('minimal-image.json')
            manifest = json.loads(manifest_bytes)
            self.assertEqual(archive.read('stage-once.py'), self.stager)
            self.assertEqual(manifest['files']['boot.img'], self.manifest['files']['boot.img'])
            with archive.open('rootfs.ext4') as stream:
                rootfs_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
            self.assertEqual(manifest['files']['rootfs.ext4'], rootfs_hash)
            self.assertIn(hashlib.sha256(manifest_bytes).hexdigest(), result.stdout)
            archive.extract('rootfs.ext4', self.root)
        result = subprocess.run([
            'debugfs', '-R', 'cat /etc/k2-unlocked/sample', str(self.root / 'rootfs.ext4'),
        ], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout, 'firmware fixture\n')

    def test_rejects_squashfs_overlay_base(self):
        with zipfile.ZipFile(self.base) as original:
            items = {name: original.read(name) for name in original.namelist()}
        items['minimal-image.json'] = json.dumps({**self.manifest, 'layout': 'squashfs-overlay'})
        with zipfile.ZipFile(self.base, 'w', compression=zipfile.ZIP_DEFLATED) as updated:
            for name, data in items.items():
                updated.writestr(name, data)
        result = self.assemble()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('before packing a SquashFS slot', result.stderr)
        self.assertFalse(self.output.exists())

    def test_refuses_base_directory_collision(self):
        (self.overlay / 'etc').write_text('collision\n')
        result = self.assemble()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('already exists', result.stderr)
        self.assertFalse(self.output.exists())

    def test_rejects_protected_paths_keys_and_saved_calibration(self):
        cases = (
            ('etc/ssh/ssh_host_ed25519_key', b'fixture', 'Protected path'),
            ('var/www/fluidd/private.txt', b'-----BEGIN OPENSSH PRIVATE KEY-----',
             'Private key content'),
            ('usr/bin/fixture', b'\x7fELF\x00-----BEGIN PRIVATE KEY-----\nfixture',
             'Private key content'),
            ('etc/k2-unlocked/defaults/trial/printer.cfg',
             b'#*# <---------- SAVE_CONFIG ---------->\n#*# z_offset = 0.5',
             'Saved printer calibration'),
        )
        for name, data, error in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                overlay = Path(folder)
                file = overlay / name
                file.parent.mkdir(parents=True)
                file.write_bytes(data)
                original = self.overlay
                self.overlay = overlay
                try:
                    result = self.assemble()
                finally:
                    self.overlay = original
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)
                self.assertFalse(self.output.exists())

    def test_accepts_documented_save_config_command_and_web_assets(self):
        config = self.overlay / 'etc/k2-unlocked/defaults/trial'
        config.mkdir(parents=True)
        (config / 'printer.cfg').write_text('# Run SAVE_CONFIG after calibration.\n')
        program = self.overlay / 'usr/bin/fixture'
        program.parent.mkdir(parents=True)
        program.write_bytes(b'\x7fELF\x00-----BEGIN PRIVATE KEY-----\n\x00')
        site = self.overlay / 'var/www/fluidd'
        site.mkdir(parents=True)
        (site / 'index.html').write_text('Fluidd fixture')
        result = self.assemble()
        self.assertEqual(result.returncode, 0, result.stderr)
