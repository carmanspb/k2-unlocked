"""Use throwaway keys, synthetic release assets and no live signing service."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import firmware_installer as installer


class InstallerTests(unittest.TestCase):
    def test_build_supplies_network_tools_without_printer_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'inputs.json').write_text('{}')
            tools = work / 'platform.tar'
            with tarfile.open(tools, 'w') as archive:
                archive.addfile(tarfile.TarInfo(installer.PACKER))
            expected = {'sbin/ip', 'sbin/modprobe', 'bin/kmod', 'sbin/wpa_supplicant',
                        'usr/sbin/dropbear', 'usr/bin/dropbearkey', 'usr/sbin/iw', 'usr/sbin/k2-network',
                        'lib/modules/test/modules.dep', 'lib/firmware/regulatory.db', 'bin/busybox'}
            with tarfile.open(work / 'rootfs.tar', 'w') as archive:
                for name in sorted(expected | {'etc/shadow', 'etc/wpa_supplicant.conf',
                                               'etc/dropbear/dropbear_ed25519_host_key', 'usr/sbin/k2-system'}):
                    if name == 'sbin/modprobe':
                        link = tarfile.TarInfo(name)
                        link.type = tarfile.SYMTYPE
                        link.linkname = '../bin/kmod'
                        archive.addfile(link)
                    else:
                        archive.addfile(tarfile.TarInfo(name))

            def check_inputs(command, check):
                root = Path(command[command.index('--rootfs') + 1])
                self.assertEqual({str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}, expected)
                self.assertEqual((root / 'sbin/modprobe').resolve(), root / 'bin/kmod')

            with patch.object(installer, 'verify', return_value={'platform-tools': tools}), \
                    patch.object(subprocess, 'run', side_effect=check_inputs) as pack:
                installer.build(work, work, '1.2.3')
                pack.assert_called_once()

    def test_sign_and_match_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'k2-unlocked-v1.2.3.zip'
            with zipfile.ZipFile(archive, 'w') as package:
                package.writestr('manifest.json', json.dumps(dict(profile='firmware', layout='squashfs-overlay',
                                 platform_version='1.0.2', firmware_version='1.2.3', kernel_release='6.18-k2')))
            (root / 'updater.cpio.gz').write_bytes(b'ram')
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
