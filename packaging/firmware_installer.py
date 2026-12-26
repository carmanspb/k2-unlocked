"""Build the target release's RAM installer and sign its channel metadata separately."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from trial_tree import names
from verify_trial_inputs import verify

PACKER = 'platform/update/pack-firmware-ram.py'
PUBLIC = Path(__file__).resolve().parents[1] / 'config/k2-unlocked.rsa.pub'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def build(work, destination, version, *, updater_source):
    manifest = json.loads((work / 'inputs.json').read_bytes())
    verify(manifest, work / 'artifacts')
    packer = updater_source.resolve(strict=True) / PACKER
    if not packer.is_file():
        raise ValueError('Missing RAM updater packer')
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch) / 'root'
        with tarfile.open(work / 'rootfs.tar') as image:
            members = names(image)
            selected = [item for name, item in members.items()
                        if name.startswith(('usr/lib/python', 'lib/', 'usr/lib/lib', 'usr/bin/python'))
                        or name in ('usr/bin/openssl', 'usr/bin/fw_printenv', 'usr/bin/fw_setenv',
                                    'bin/busybox', 'etc/k2-unlocked/fw_env.config',
                                    'bin/kmod', 'sbin/modprobe', 'sbin/ip', 'sbin/wpa_supplicant',
                                    'usr/sbin/iw', 'usr/sbin/k2-network', 'usr/sbin/dropbear',
                                    'usr/bin/dropbearkey', 'usr/sbin/k2-application-settings',
                                    'etc/k2-unlocked/defaults/klipper/K2Plus.cfg',
                                    'etc/k2-unlocked/defaults/klipper/printer-overrides.cfg',
                                    'etc/k2-unlocked/defaults/klipper/K2Pro.cfg')]
            image.extractall(root, members=selected, filter='data')
        subprocess.run([sys.executable, '-B', packer, '--rootfs', root,
                        '--archive', destination / f'k2-unlocked-v{version}.zip',
                        '--output', destination / 'updater.cpio.gz'], check=True)


def sign(assets, destination, key, history=None, public=PUBLIC):
    firmware, = assets.glob('k2-unlocked-v*.zip')
    version = firmware.stem.removeprefix('k2-unlocked-v')
    if not re.fullmatch(r'\d+\.\d+\.\d+(?:-(?:alpha|beta)\.[1-9]\d*)?', version):
        raise ValueError('Invalid firmware version')
    with zipfile.ZipFile(firmware) as package:
        manifest = json.loads(package.read('manifest.json'))
    if manifest['firmware_version'] != version or manifest['profile'] != 'firmware' or manifest['layout'] != 'squashfs-overlay':
        raise ValueError('Expected assembled firmware')
    result = dict(version=version, platform=manifest['platform_version'], kernel=manifest['kernel_release'],
                  firmware_sha256=digest(firmware), installer_sha256=digest(assets / 'updater.cpio.gz'))
    if 'alpine_version' in manifest:
        alpine = manifest['alpine_version']
        if not isinstance(alpine, str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', alpine):
            raise ValueError('Invalid Alpine release')
        result['alpine'] = alpine
    notes = assets / 'release-notes.md'
    if notes.is_file() and notes.stat().st_size <= 40000:
        result['notes'] = notes.read_text()
    if history:
        result['assemblies'] = json.loads(history.read_bytes())
    with tempfile.TemporaryDirectory() as scratch:
        raw = Path(scratch) / 'latest.json'
        raw.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
        if raw.stat().st_size > 256 * 1024:
            raise ValueError('Channel metadata exceeds the K2 System limit')
        signature = raw.with_suffix('.json.sig')
        subprocess.run(['openssl', 'dgst', '-sha256', '-sign', key, '-out', signature, raw], check=True)
        subprocess.run(['openssl', 'dgst', '-sha256', '-verify', public, '-signature', signature, raw], check=True)
        destination.mkdir(parents=True, exist_ok=True)
        for path in (raw, signature):
            (destination / path.name).write_bytes(path.read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    assemble = commands.add_parser('build')
    assemble.add_argument('work', type=Path)
    assemble.add_argument('destination', type=Path)
    assemble.add_argument('version')
    assemble.add_argument('--updater-source', type=Path, required=True)
    publish = commands.add_parser('sign')
    publish.add_argument('assets', type=Path)
    publish.add_argument('destination', type=Path)
    publish.add_argument('--key', type=Path, required=True)
    publish.add_argument('--history', type=Path)
    args = vars(parser.parse_args())
    command = args.pop('action')
    (build if command == 'build' else sign)(**args)
