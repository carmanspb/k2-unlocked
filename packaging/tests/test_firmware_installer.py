"""Use throwaway keys, synthetic release assets and no live signing service."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

from git_fixture_env import isolate_git_fixture
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import firmware_installer as installer
from bundle_assembled_trial import firmware_identity


class InstallerTests(unittest.TestCase):
    @staticmethod
    def inputs(revision, branch='develop'):
        item = {'repository': 'carmanspb/k2-unlocked-platform', 'branch': branch, 'revision': revision}
        return {'artifacts': {'platform': dict(item), 'platform-tools': dict(item)}}

    def test_assembly_checkout_includes_maintenance_artwork(self):
        # Exercise the actual assembly action's checkout contract. The selected
        # Platform packer and verifier both read these audited source files.
        action = Path(__file__).resolve().parents[2] / '.github/actions/assemble-firmware/action.yml'
        checkout = action.read_text().split('    - name: Check out the reviewed RAM updater\n', 1)[1]
        paths = checkout.split('        sparse-checkout: |\n', 1)[1].split('    - name:', 1)[0]
        sparse_paths = {line.strip() for line in paths.splitlines() if line.strip()}
        self.assertIn('compatibility-check/assets', sparse_paths)

    def test_select_exact_fresh_and_retained_platform_sources(self):
        for channel, branch in [('stable', 'main'), ('alpha', 'develop'), ('beta', 'develop')]:
            revision = 'a' * 40
            candidate = {'channel': channel, 'release_platform': True, 'platform': {'source': {
                'repository': 'carmanspb/k2-unlocked-platform', 'branch': branch, 'source_commit': revision}}}
            with patch.object(subprocess, 'check_output') as lookup:
                self.assertEqual(installer.resolve_source(candidate), revision)
                lookup.assert_not_called()
            manifest = self.inputs(revision, branch)
            with tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                (work / 'inputs.json').write_text(json.dumps(manifest))
                with patch.object(installer, 'verify') as verify:
                    installer.verify_selection(work, candidate, revision)
                    verify.assert_called_once_with(manifest, work / 'artifacts')
                    with self.assertRaisesRegex(ValueError, 'Fresh updater source differs'):
                        installer.verify_selection(work, candidate, 'b' * 40)
                    candidate['release_platform'] = False
                    with patch.object(subprocess, 'check_output', return_value='b' * 40 + '\n') as lookup:
                        self.assertEqual(installer.resolve_source(candidate), 'b' * 40)
                        lookup.assert_called_once_with(
                            ['gh', 'api', f'repos/carmanspb/k2-unlocked-platform/git/ref/heads/{branch}',
                             '--jq', '.object.sha'], text=True)
                        installer.verify_selection(work, candidate, 'b' * 40)
                        lookup.assert_called_once()  # No moving source lookup in the assembly job.
            for key, invalid in [('revision', 'c' * 40), ('repository', 'other/k2-unlocked-platform'),
                                 ('branch', 'wrong')]:
                modified = self.inputs(revision, branch)
                modified['artifacts']['platform-tools'][key] = invalid
                with self.assertRaisesRegex(ValueError, 'exact selected Platform'):
                    installer.updater_revision(modified)

    def test_refuse_stale_or_locally_changed_checkout(self):
        isolate_git_fixture(self)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            path = root / 'source.py'
            path.write_text('selected migration\n')
            subprocess.run(['git', '-C', str(root), 'add', 'source.py'], check=True)
            subprocess.run(['git', '-C', str(root), '-c', 'user.name=Test', '-c', 'user.email=test@example.test',
                            'commit', '-qm', 'source'], check=True)
            revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
            installer.verify_updater_checkout(root, revision)
            with self.assertRaisesRegex(ValueError, 'differs from selected Platform'):
                installer.verify_updater_checkout(root, 'b' * 40)
            path.write_text('stale migration\n')
            with self.assertRaisesRegex(ValueError, 'local changes'):
                installer.verify_updater_checkout(root, revision)

    def test_refuse_stale_embedded_migration_and_handoff(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            paths = source / 'platform/update'
            paths.mkdir(parents=True)
            members = {}
            for name, filename in [('installer/firmware_ram.py', 'firmware_ram.py'),
                                   ('installer/firmware_config.py', 'firmware_config.py'),
                                   ('init', 'firmware-init')]:
                content = filename.encode()
                (paths / filename).write_bytes(content)
                members[name] = content
            handoff = io.BytesIO()
            with zipfile.ZipFile(handoff, 'w') as archive:
                archive.writestr('__main__.py', 'selected handoff')
            (paths / 'firmware_handoff.py').write_text('selected handoff')
            members['handoff.py'] = handoff.getvalue()
            members['installer/printer-overrides.cfg'] = b'target template'
            with patch.object(installer.runpy, 'run_path', return_value={'members': lambda _: members}):
                installer.verify_embedded_updater(source, source / 'updater.cpio.gz', b'target template')
                del members['installer/printer-overrides.cfg']
                with self.assertRaisesRegex(ValueError, 'lacks the exact target hardware'):
                    installer.verify_embedded_updater(source, source / 'updater.cpio.gz', b'target template')
                members['installer/printer-overrides.cfg'] = b'target template'
                members['installer/firmware_config.py'] = b'old migration'
                with self.assertRaisesRegex(ValueError, 'Embedded RAM updater differs'):
                    installer.verify_embedded_updater(source, source / 'updater.cpio.gz', b'target template')
                members['installer/firmware_config.py'] = (paths / 'firmware_config.py').read_bytes()
                (paths / 'firmware_handoff.py').write_text('new handoff')
                with self.assertRaisesRegex(ValueError, 'Embedded firmware handoff differs'):
                    installer.verify_embedded_updater(source, source / 'updater.cpio.gz', b'target template')

    def test_build_supplies_network_tools_without_printer_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            revision = 'a' * 40
            (work / 'inputs.json').write_text(json.dumps(self.inputs(revision)))
            with zipfile.ZipFile(work / 'k2-unlocked-v1.2.3.zip', 'w') as package:
                package.writestr('manifest.json', json.dumps({'updater_source_revision': revision}))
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
                        'etc/k2-unlocked/defaults/klipper/K2Pro.cfg',
                        'etc/k2-unlocked/defaults/klipper/cartographer-K2Plus.cfg',
                        'etc/k2-unlocked/defaults/klipper/cartographer-K2Pro.cfg',
                        'etc/k2-unlocked/defaults/print-watch/print-watch.cfg',
                        'etc/k2-unlocked/defaults/creality-bridge/creality-bridge.cfg'}
            service_defaults = {
                'etc/k2-unlocked/defaults/print-watch/print-watch.cfg':
                    b'[print_watch]\nenabled=false\n',
                'etc/k2-unlocked/defaults/creality-bridge/creality-bridge.cfg':
                    b'[creality_bridge]\nenabled=false\n',
            }
            with tarfile.open(work / 'rootfs.tar', 'w') as archive:
                for name in sorted(expected | {'etc/shadow', 'etc/wpa_supplicant.conf',
                                               'etc/dropbear/dropbear_ed25519_host_key', 'usr/sbin/k2-system'}):
                    if name == 'sbin/modprobe':
                        link = tarfile.TarInfo(name)
                        link.type = tarfile.SYMTYPE
                        link.linkname = '../bin/kmod'
                        archive.addfile(link)
                    else:
                        entry = tarfile.TarInfo(name)
                        content = service_defaults.get(name, b'')
                        entry.size = len(content)
                        archive.addfile(entry, io.BytesIO(content))

            def check_inputs(command, check):
                self.assertEqual(command[2], packer)
                root = Path(command[command.index('--rootfs') + 1])
                self.assertEqual({str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}, expected)
                self.assertEqual((root / 'sbin/modprobe').resolve(), root / 'bin/kmod')
                for name, content in service_defaults.items():
                    self.assertEqual((root / name).read_bytes(), content)

            with patch.object(installer, 'verify', return_value={'platform-tools': tools}), \
                    patch.object(installer, 'verify_updater_checkout') as checkout, \
                    patch.object(installer, 'verify_embedded_updater') as embedded, \
                    patch.object(subprocess, 'run', side_effect=check_inputs) as pack:
                installer.build(work, work, '1.2.3', updater_source=source)
                pack.assert_called_once()
                checkout.assert_called_once_with(source, revision)
                embedded.assert_called_once_with(source, work / 'updater.cpio.gz', b'')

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
