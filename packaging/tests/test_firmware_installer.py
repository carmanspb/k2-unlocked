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
from bundle_assembled_trial import firmware_identity


class InstallerTests(unittest.TestCase):
    def test_build_supplies_network_tools_without_printer_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'inputs.json').write_text('{}')
            source = work / 'updater'
            packer = source / installer.PACKER
            packer.parent.mkdir(parents=True)
            packer.touch()
            tools = work / 'platform.tar'
            with tarfile.open(tools, 'w') as archive:
                archive.addfile(tarfile.TarInfo(installer.PACKER))
            expected = {'sbin/ip', 'sbin/modprobe', 'bin/kmod', 'sbin/wpa_supplicant',
                        'usr/sbin/dropbear', 'usr/bin/dropbearkey', 'usr/sbin/iw', 'usr/sbin/k2-network',
                        'lib/modules/test/modules.dep', 'lib/firmware/regulatory.db', 'bin/busybox',
                        'usr/sbin/k2-application-settings', 'etc/k2-unlocked/defaults/klipper/K2Plus.cfg',
                        'etc/k2-unlocked/defaults/klipper/printer-overrides.cfg',
                        'etc/k2-unlocked/defaults/klipper/K2Pro.cfg'}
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
                self.assertEqual(command[2], packer)
                root = Path(command[command.index('--rootfs') + 1])
                self.assertEqual({str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}, expected)
                self.assertEqual((root / 'sbin/modprobe').resolve(), root / 'bin/kmod')

            with patch.object(installer, 'verify', return_value={'platform-tools': tools}), \
                    patch.object(subprocess, 'run', side_effect=check_inputs) as pack:
                installer.build(work, work, '1.2.3', updater_source=source)
                pack.assert_called_once()

            packer.unlink()
            with patch.object(installer, 'verify', return_value={'platform-tools': tools}), \
                    self.assertRaisesRegex(ValueError, 'Missing RAM updater'):
                installer.build(work, work, '1.2.3', updater_source=source)

    def test_identity_uses_the_assembled_linux_release(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / 'rootfs.tar'
            for value in ('3.25.1', '3.25', ''):
                with tarfile.open(image, 'w') as archive:
                    for name, content in [('etc/k2-unlocked/firmware-version', '5.3.1'),
                                          ('usr/lib/os-release', 'K2_PLATFORM_VERSION="2.0.3"'),
                                          ('etc/alpine-release', value)]:
                        source = root / 'input'
                        source.write_text(content + '\n')
                        archive.add(source, arcname=name)
                if value == '3.25.1':
                    self.assertEqual(firmware_identity(image), dict(firmware_version='5.3.1',
                                     platform_version='2.0.3', alpine_version=value))
                else:
                    with self.assertRaisesRegex(ValueError, 'Invalid Alpine'):
                        firmware_identity(image)

    def test_sign_and_match_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'k2-unlocked-v1.2.3.zip'
            with zipfile.ZipFile(archive, 'w') as package:
                package.writestr('manifest.json', json.dumps(dict(profile='firmware', layout='squashfs-overlay',
                                 alpine_version='3.25.1', platform_version='1.0.2',
                                 firmware_version='1.2.3', kernel_release='6.18-k2')))
            (root / 'updater.cpio.gz').write_bytes(b'ram')
            key, public = root / 'test.pem', root / 'test.pub'
            subprocess.run(['openssl', 'genrsa', '-out', key, '2048'], check=True)
            subprocess.run(['openssl', 'pkey', '-in', key, '-pubout', '-out', public], check=True)
            installer.sign(root, root / 'site', key, public=public)
            release = json.loads((root / 'site/latest.json').read_bytes())
            self.assertEqual(release['alpine'], '3.25.1')
            self.assertEqual(release['firmware_sha256'], installer.digest(archive))
            self.assertEqual(release['installer_sha256'], hashlib.sha256(b'ram').hexdigest())
            self.assertEqual(release['platform'], '1.0.2')
            archive.rename(root / 'k2-unlocked-v1.2.4.zip')
            with self.assertRaises(ValueError):
                installer.sign(root, root / 'site', key, public=public)
