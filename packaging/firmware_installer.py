"""Build the target release's RAM installer and sign its channel metadata separately."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import runpy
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


def updater_revision(manifest):
    """Select the source identified by the verified Platform artifacts."""
    platform = manifest['artifacts']['platform']
    tools = manifest['artifacts']['platform-tools']
    revision = platform['revision']
    if (platform['repository'] != 'carmanspb/k2-unlocked-platform'
            or platform['branch'] not in {'main', 'develop'}
            or (tools['repository'], tools['branch'], tools['revision'])
            != (platform['repository'], platform['branch'], revision)
            or not re.fullmatch(r'[0-9a-f]{40}', revision)):
        raise ValueError('Updater requires the exact selected Platform and tools revision')
    return revision


def resolve_source(candidate):
    """Resolve once in the version job, before assembly or a failed-job retry."""
    if candidate['channel'] not in {'stable', 'alpha', 'beta'} or type(candidate['release_platform']) is not bool:
        raise ValueError('Invalid updater source selection')
    if candidate['release_platform']:
        source = candidate['platform']['source']
        if source['repository'] != 'carmanspb/k2-unlocked-platform' or source['branch'] not in {'main', 'develop'}:
            raise ValueError('Invalid selected Platform updater repository')
        if candidate['channel'] == 'stable' and source['branch'] != 'main':
            raise ValueError('Stable updater must use reviewed Platform main')
        revision = source['source_commit']
    else:
        # Keep the retained Platform/kernel bytes. Resolve the current
        # reviewed updater branch once so fixes need not force a kernel build.
        branch = 'main' if candidate['channel'] == 'stable' else 'develop'
        revision = subprocess.check_output(
            ['gh', 'api', f'repos/carmanspb/k2-unlocked-platform/git/ref/heads/{branch}',
             '--jq', '.object.sha'], text=True).strip()
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected exact RAM updater source revision')
    return revision


def verify_selection(work, candidate, revision):
    manifest = json.loads((work / 'inputs.json').read_bytes())
    verify(manifest, work / 'artifacts')
    platform = updater_revision(manifest)
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected exact RAM updater source revision')
    if candidate['release_platform'] and (revision != platform or
            revision != candidate['platform']['source']['source_commit']):
        raise ValueError('Fresh updater source differs from verified selected Platform revision')


def select_source(work, candidate, revision):
    verify_selection(work, json.loads(candidate.read_bytes()), revision)


def verify_updater_checkout(source, revision):
    actual = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != revision:
        raise ValueError('RAM updater checkout differs from selected Platform revision')
    changes = subprocess.check_output(
        ['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=all'], text=True)
    if changes.strip():
        raise ValueError('RAM updater checkout contains local changes')


def verify_embedded_updater(source, archive, target_overrides):
    # Reuse the selected Platform's CPIO parser. Verify the real migration
    # and handoff entry points, not just the archive's target-image digest.
    directory = source / 'platform/update'
    members = runpy.run_path(str(directory / 'verify-firmware-updater.py'))['members'](archive)
    for name, path in [('installer/firmware_ram.py', 'firmware_ram.py'),
                       ('installer/firmware_config.py', 'firmware_config.py'),
                       ('init', 'firmware-init')]:
        if members.get(name) != (directory / path).read_bytes():
            raise ValueError(f'Embedded RAM updater differs from selected source: {name}')
    if not target_overrides or members.get('installer/printer-overrides.cfg') != target_overrides:
        raise ValueError('RAM updater lacks the exact target hardware override template')
    with zipfile.ZipFile(io.BytesIO(members['handoff.py'])) as handoff:
        if handoff.read('__main__.py') != (directory / 'firmware_handoff.py').read_bytes():
            raise ValueError('Embedded firmware handoff differs from selected source')


def build(work, destination, version, *, updater_source):
    manifest = json.loads((work / 'inputs.json').read_bytes())
    verify(manifest, work / 'artifacts')
    source = updater_source.resolve(strict=True)
    packer = source / PACKER
    if not packer.is_file():
        raise ValueError('Missing RAM updater packer')
    # The ZIP is the immutable published receipt for the independently
    # resolved updater source, including retained Platform releases.
    with zipfile.ZipFile(destination / f'k2-unlocked-v{version}.zip') as package:
        revision = json.loads(package.read('manifest.json')).get('updater_source_revision', '')
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Missing exact RAM updater source in firmware manifest')
    verify_updater_checkout(source, revision)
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
                                    'etc/k2-unlocked/defaults/klipper/K2Pro.cfg',
                                    'etc/k2-unlocked/defaults/klipper/cartographer-K2Plus.cfg',
                                    'etc/k2-unlocked/defaults/klipper/cartographer-K2Pro.cfg',
                                    'etc/k2-unlocked/defaults/print-watch/print-watch.cfg',
                                    'etc/k2-unlocked/defaults/creality-bridge/creality-bridge.cfg')]
            image.extractall(root, members=selected, filter='data')
        subprocess.run([sys.executable, '-B', packer, '--rootfs', root,
                        '--archive', destination / f'k2-unlocked-v{version}.zip',
                        '--output', destination / 'updater.cpio.gz'], check=True)
        verify_embedded_updater(source, destination / 'updater.cpio.gz',
                                (root / 'etc/k2-unlocked/defaults/klipper/printer-overrides.cfg').read_bytes())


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
    select = commands.add_parser('select-source')
    select.add_argument('work', type=Path)
    select.add_argument('--candidate', type=Path, required=True)
    select.add_argument('--revision', required=True)
    publish = commands.add_parser('sign')
    publish.add_argument('assets', type=Path)
    publish.add_argument('destination', type=Path)
    publish.add_argument('--key', type=Path, required=True)
    publish.add_argument('--history', type=Path)
    args = vars(parser.parse_args())
    command = args.pop('action')
    {'build': build, 'select-source': select_source, 'sign': sign}[command](**args)
