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
        subprocess.run(['mke2fs', '-q', '-t', 'ext4', '-F', str(self.image)], check=True)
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

    def test_refuses_base_directory_collision(self):
        (self.overlay / 'lost+found').write_text('collision\n')
        result = self.assemble()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('already exists', result.stderr)
        self.assertFalse(self.output.exists())
