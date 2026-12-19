"""Use throwaway keys, synthetic release assets and no live signing service."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import firmware_installer as installer


class InstallerTests(unittest.TestCase):
    def test_sign_and_match_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'k2-unlocked-v1.2.3.zip'
            with zipfile.ZipFile(archive, 'w') as package:
                package.writestr('manifest.json', json.dumps(dict(profile='firmware', layout='squashfs-overlay',
                                 platform_version='1.0.2', firmware_version='1.2.3', kernel_release='6.18-k2')))
            (root / 'installer.cpio.gz').write_bytes(b'ram')
            key, public = root / 'test.pem', root / 'test.pub'
            subprocess.run(['openssl', 'genrsa', '-out', key, '2048'], check=True)
            subprocess.run(['openssl', 'pkey', '-in', key, '-pubout', '-out', public], check=True)
            installer.sign(root, root / 'site', key, public=public)
            release = json.loads((root / 'site/latest.json').read_bytes())
            self.assertEqual(release['firmware_sha256'], installer.digest(archive))
            self.assertEqual(release['installer_sha256'], hashlib.sha256(b'ram').hexdigest())
            self.assertEqual(release['platform'], '1.0.2')
            archive.rename(root / 'k2-unlocked-v1.2.4.zip')
            with self.assertRaises(ValueError):
                installer.sign(root, root / 'site', key, public=public)
