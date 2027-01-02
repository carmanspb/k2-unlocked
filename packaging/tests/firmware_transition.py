"""Artifact-based upgrade regression; real migration, modeled boot/partition boundary.

Run against a published source and assembled candidate; no device is opened.
The caller supplies the selected Platform updater checkout and qemu-arm.
"""
import argparse
import io
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from firmware_installer import PUBLIC, digest
from firmware_version import FIRMWARE_TAG
from firmware_pages import REPO, download

BUS = {'k2-hardware-bus', 'k2-unlocked-hardware-bus'}
MODELS = {'k2-plus': 'K2Plus', 'k2-pro': 'K2Pro'}
CALIBRATION = (b'#*# <---------------------- SAVE_CONFIG ---------------------->\n'
               b'#*# DO NOT EDIT THIS BLOCK OR BELOW. The contents are auto-generated.\n'
               b'#*#\n#*# [extruder]\n#*# pid_kp = 12.345\n'
               b'#*# pid_ki = 1.23\n#*# pid_kd = 56.78\n')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify_source(archive, metadata, signature):
    subprocess.run(['openssl', 'dgst', '-sha256', '-verify', PUBLIC, '-signature',
                    signature, metadata], check=True, stdout=subprocess.DEVNULL)
    release = json.loads(metadata.read_bytes())
    require(digest(archive) == release['firmware_sha256'], 'Previous ZIP differs from signed offer')
    return release['version']


def channel(version):
    match = FIRMWARE_TAG.fullmatch('v' + version)
    require(match is not None, 'Unsupported release version')
    return match[4] or 'stable'


def transition_channel(previous, candidate, control=False):
    old, new = channel(previous), channel(candidate)
    def order(version):
        match = FIRMWARE_TAG.fullmatch('v' + version)
        return (*map(int, match.groups()[:3]), int(match[5] or 0))
    require(order(candidate) > order(previous), 'Candidate is not a newer release')
    require(old == new or control, 'Firmware transition must stay on its selected channel')
    return old == new


def metadata_url(release_channel):
    if release_channel == 'stable':
        return 'https://k2unlocked.org/firmware/latest.json'
    return 'https://dev.k2unlocked.org/firmware/' + release_channel + '/latest.json'


def download_offer_file(url, path, limit):
    with urlopen(url, timeout=30) as response:
        data = response.read(limit + 1)
    require(0 < len(data) <= limit, 'Invalid signed firmware metadata size')
    path.write_bytes(data)


def retrieve_previous(version, folder):
    url = metadata_url(channel(version))
    metadata, signature = folder / 'latest.json', folder / 'latest.json.sig'
    download_offer_file(url, metadata, 256 << 10)
    download_offer_file(url + '.sig', signature, 4096)
    subprocess.run(['openssl', 'dgst', '-sha256', '-verify', PUBLIC, '-signature',
                    signature, metadata], check=True, stdout=subprocess.DEVNULL)
    previous = json.loads(metadata.read_bytes())['version']
    transition_channel(previous, version)
    release = json.loads(subprocess.check_output(
        ['gh', 'api', f'repos/{REPO}/releases/tags/v{previous}']))
    require(release['tag_name'] == 'v' + previous and not release['draft'],
            'Previous offered release is not published')
    name = 'k2-unlocked-v' + previous + '.zip'
    asset, = [item for item in release['assets'] if item['name'] == name]
    archive = folder / name
    download(asset, archive, 512 << 20)
    return archive, metadata, signature


def rootfs(archive, folder, expected):
    folder.mkdir()
    with zipfile.ZipFile(archive) as package:
        manifest = json.loads(package.read('manifest.json'))
        require(manifest['firmware_version'] == expected, 'Firmware version mismatch')
        require(manifest['layout'] == 'squashfs-overlay', 'Expected installed overlay image')
        require(package.getinfo('rootfs.ext4').file_size == 300 << 20,
                'Unexpected firmware rootfs size')
        with package.open('rootfs.ext4') as source, (folder / 'rootfs.ext4').open('xb') as dest:
            shutil.copyfileobj(source, dest)
    require(digest(folder / 'rootfs.ext4') == manifest['files']['rootfs.ext4'],
            'Firmware rootfs digest mismatch')
    subprocess.run(['debugfs', '-R', 'dump /writable.ext4 ' + str(folder / 'writable.ext4'),
                    folder / 'rootfs.ext4'], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return manifest, folder / 'writable.ext4'


def installed_file(image, name):
    return subprocess.check_output(['debugfs', '-R', 'cat /upper/' + name, image],
                                   stderr=subprocess.DEVNULL)


def packages(image):
    data = installed_file(image, 'lib/apk/db/installed').decode()
    entries = {}
    for record in data.split('\n\n'):
        fields = {line[:1]: line[2:] for line in record.splitlines() if line[:2] in ('P:', 'V:', 'D:')}
        if 'P' in fields:
            entries[fields['P']] = fields
    require({'k2-system', 'k2-unlocked-klipper'} <= entries.keys(), 'Missing installed legacy service')
    return entries


def bus_pair(entries, image):
    present = BUS & entries.keys()
    require(not present or present == BUS, 'Incomplete Hardware Bus package pair')
    script = installed_file(image, 'etc/init.d/k2-klipper')
    if not present:
        require(b'need k2-application-settings k2-hardware-bus' not in script,
                'Legacy Klipper unexpectedly depends on Hardware Bus')
        return False
    require('k2-unlocked-hardware-bus' in entries['k2-unlocked-klipper']['D'],
            'Klipper lacks native package dependency')
    require('k2-hardware-bus' in entries['k2-unlocked-hardware-bus']['D'],
            'Native package lacks service dependency')
    require(b'need k2-application-settings k2-hardware-bus' in script,
            'Klipper startup does not depend on Hardware Bus')
    require(installed_file(image, 'usr/sbin/k2-hardware-bus').startswith(b'\x7fELF'),
            'Missing installed native binary')
    require(installed_file(image, 'usr/lib/k2-unlocked/klipper/klippy/extras/k2_hardware_bus_client.py'),
            'Missing installed client')
    require(b'--ready-fd 3' in installed_file(image, 'etc/init.d/k2-hardware-bus'),
            'Expected real service readiness')
    for name in ('recovery-v1.conf', 'readiness-v1.conf'):
        require(installed_file(image, 'etc/k2-unlocked/hardware-bus/' + name), 'Missing bus policy')
    return True


def platform_file(platform, revision, name):
    require(re.fullmatch(r'[0-9a-f]{40}', revision), 'Expected selected updater revision')
    return subprocess.check_output(['git', '-C', platform, 'show',
                                    revision + ':platform/update/' + name])


def installer_members(updater, archive, platform, candidate, work, target_image):
    revision = candidate['updater_source_revision']
    parser = work / 'verify-firmware-updater.py'
    parser.write_bytes(platform_file(platform, revision, parser.name))
    files = runpy.run_path(str(parser))['members'](updater)
    target = json.loads(files['target.json'])
    require(target['sha256'] == digest(archive), 'RAM updater belongs to a different ZIP')
    require(target['files'] == candidate['files'], 'RAM updater payload mismatch')
    for name in ('firmware_ram.py', 'firmware_config.py'):
        require(files['installer/' + name] == platform_file(platform, revision, name),
                'Embedded updater source mismatch')
    with zipfile.ZipFile(io.BytesIO(files['handoff.py'])) as handoff:
        require(handoff.read('__main__.py') == platform_file(platform, revision, 'firmware_handoff.py'),
                'Embedded handoff source mismatch')
    require(files['installer/settings'] == installed_file(target_image, 'usr/sbin/k2-application-settings'),
            'Embedded settings helper differs from target package')
    return files, target


def extract_installer(files, folder):
    folder.mkdir()
    for name, data in files.items():
        if name.startswith('installer/') and name.count('/') == 1:
            path = folder / name.split('/')[1]
            path.write_bytes(data)
            if path.name == 'settings':
                path.chmod(0o700)
    return folder


def configure_old(image, model, udisk, config, source_channel):
    config.mkdir(parents=True)
    config.chmod(0o2770)
    defaults = 'etc/k2-unlocked/defaults/klipper/'
    printer = installed_file(image, defaults + MODELS[model] + '.cfg')
    require(printer, 'Missing source printer profile')
    (config / 'printer.cfg').write_bytes(printer.rstrip() + b'\n\n' + CALIBRATION)
    overrides = installed_file(image, defaults + 'printer-overrides.cfg')
    require(overrides, 'Missing source override template')
    overrides = overrides.replace(b'# [include dxc2.cfg]', b'[include dxc2.cfg]')
    overrides = overrides.replace(b'# [external_rfid_reader]\n# enabled: False',
                                  b'[external_rfid_reader]\nenabled: False')
    require(b'[include dxc2.cfg]' in overrides.splitlines() and b'enabled: False' in overrides.splitlines(),
            'Fixture could not enable supported source hardware settings')
    (config / 'printer-overrides.cfg').write_bytes(overrides)
    (config / 'moonraker.secrets').write_bytes(b'fixture secret only\n')
    (config / 'unmanaged.cfg').write_bytes(b'[fixture]\noption: value\n')
    state = udisk / '.k2-unlocked/system/platform'
    state.mkdir(parents=True)
    (state / 'firmware-channel').write_text(source_channel + '\n')
    return state


class ModeledStorage:
    """Record the boundary that would write partitions or switch actual boot state."""

    def __init__(self, slot):
        self.default = slot
        self.events = []

    def check_targets(self, slot, fallback, payloads):
        require(slot != fallback and set(payloads) == {'rootfs.ext4', 'boot.img'},
                'Invalid target partition plan')

    def default_slot(self):
        return self.default

    def select(self, slot):
        self.default = slot
        self.events.append(('select', slot))

    def write_and_verify(self, slot, name, path, expected, **kwargs):
        require(slot != self.default, 'Writing selected fallback')
        require(path.name == name and expected['size'] > 0, 'Wrong image plan')
        self.events.append(('modeled-write', slot, name))

    def trial(self, slot):
        require(slot != self.default, 'Candidate trial targets fallback')
        self.events.append(('trial', slot))


def run_migration(ram, folder, image, target, model, slot, emulator, source_channel):
    udisk = folder / (model + '-' + slot)
    config = udisk / '.k2-unlocked/printer_data/config'
    state = configure_old(image, model, udisk, config, source_channel)
    stage = udisk / '.k2-firmware-update'
    stage.mkdir(mode=0o700)
    firmware_config = ram.firmware_config
    merge = firmware_config.merge_settings
    original_run = subprocess.run

    def run_helper(args, **kwargs):
        if Path(args[0]) == folder / 'settings':
            args = [emulator, *args]
        return original_run(args, **kwargs)

    fallback = 'B' if slot == 'A' else 'A'
    storage = ModeledStorage(slot)
    target = dict(target, model=model)
    with (patch.object(firmware_config, 'MOONRAKER_UID', os.geteuid()),
          patch.object(firmware_config, 'CONFIG_GID', config.stat().st_gid),
          patch.object(firmware_config, 'merge_settings',
                       side_effect=lambda disk, saved, model: merge(disk, saved, model, folder)),
          patch.object(firmware_config.subprocess, 'run', side_effect=run_helper),
          patch.object(ram, 'screen')):
        ram.install(storage, stage, target, slot, slot, storage.select, storage.trial)
    require(storage.events == [('select', fallback), ('modeled-write', slot, 'rootfs.ext4'),
                               ('modeled-write', slot, 'boot.img'), ('trial', slot)],
            'Fallback/installation/trial order changed')
    check_migration(config, state, source_channel)
    return storage.events


def check_migration(config, state, source_channel):
    require((config / 'printer.cfg').read_bytes().endswith(CALIBRATION), 'Saved calibration lost')
    overrides = (config / 'printer-overrides.cfg').read_bytes().splitlines()
    require(b'[include dxc2.cfg]' in overrides and b'enabled: False' in overrides,
            'Supported hardware choices lost')
    require((state / 'firmware-channel').read_text() == source_channel + '\n', 'Channel preference changed')
    require((config / 'moonraker.secrets').read_bytes() == b'fixture secret only\n', 'Secret changed')
    require(not (config / 'unmanaged.cfg').exists(), 'Unmanaged active config replayed')
    backup, = (config / 'backups').glob('config-firmware-*.tar.gz')
    with tarfile.open(backup) as archive:
        require(archive.extractfile('config/unmanaged.cfg').read() == b'[fixture]\noption: value\n',
                'Unmanaged config backup missing')
        require('config/moonraker.secrets' not in archive.getnames(), 'Secret entered backup')


def run(args):
    with zipfile.ZipFile(args.candidate) as package:
        version = json.loads(package.read('manifest.json'))['firmware_version']
    with tempfile.TemporaryDirectory(prefix='firmware-transition-') as scratch:
        work = Path(scratch)
        previous = (args.previous, args.metadata, args.signature)
        if args.published_source:
            require(not any(previous) and not args.cross_channel_control,
                    'Published transition must use exact same-channel offer')
            previous = retrieve_previous(version, work)
        require(all(previous), 'Provide the previous signed release or use the published source')
        prior_version = verify_source(*previous)
        same_channel = transition_channel(prior_version, version, args.cross_channel_control)
        source_sha = json.loads(previous[1].read_bytes())['firmware_sha256']
        prior, old = rootfs(previous[0], work / 'previous', prior_version)
        candidate, new = rootfs(args.candidate, work / 'candidate', version)
        old_packages, new_packages = packages(old), packages(new)
        old_bus = bus_pair(old_packages, old)
        new_bus = bus_pair(new_packages, new)
        require(new_bus, 'Expected Hardware Bus in candidate')
        files, target = installer_members(args.updater, args.candidate, args.platform, candidate, work, new)
        installer = extract_installer(files, work / 'installer')
        script = work / 'handoff.py'
        script.write_bytes(files['handoff.py'])
        subprocess.run([sys.executable, '-IB', script, '--verify-package', args.candidate], check=True)
        sys.path.insert(0, str(installer))
        import firmware_ram as ram
        models = MODELS.keys() & set(prior['models']) & set(candidate['models'])
        require(models == MODELS.keys(), 'Missing previously supported migration model')
        for model in sorted(models):
            for slot in ('A', 'B'):
                events = run_migration(ram, installer, old, target, model, slot, args.emulator,
                                       channel(prior_version))
                print(json.dumps({'model': model, 'source': prior_version, 'candidate': version,
                                  'same_channel': same_channel, 'source_slot': slot,
                                  'source_zip_sha256': source_sha,
                                  'candidate_zip_sha256': target['sha256'],
                                  'source_k2_system': old_packages['k2-system']['V'],
                                  'candidate_k2_system': new_packages['k2-system']['V'],
                                  'old_bus': old_bus, 'new_bus': new_bus,
                                  'modeled_boot_boundary': events, 'migration': 'passed'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('previous', 'metadata', 'signature'):
        parser.add_argument('--' + argument, type=Path)
    for argument in ('candidate', 'updater', 'platform', 'emulator'):
        parser.add_argument('--' + argument, type=Path, required=True)
    parser.add_argument('--published-source', action='store_true',
                        help='Retrieve the previous signed release offered on the candidate channel')
    parser.add_argument('--cross-channel-control', action='store_true',
                        help='Local compatibility experiment only, not a release channel pass')
    run(parser.parse_args())
