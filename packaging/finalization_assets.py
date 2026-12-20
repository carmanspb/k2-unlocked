"""Stage durable firmware and feed assets without rebuilding or replacing bytes."""

import base64
import hashlib
import json
import re
from pathlib import Path
import shutil
import subprocess
import zipfile

from apk_feed import parse_tag, channel_entries, RELEASE_CHANNELS
from verify_trial_inputs import manifest_digest
from finalization_state import REPOSITORY


def release_asset(repository, record, name, destination, transport):
    matches = [asset for asset in record['assets'] if asset['name'] == name]
    if len(matches) != 1:
        raise ValueError(f'Expected one exact released asset: {name}')
    asset, = matches
    expected = (asset.get('digest') or '').removeprefix('sha256:')
    if not transport.DIGEST.fullmatch(expected):
        raise ValueError('Released provenance asset requires an immutable checksum')
    with destination.open('xb') as output:
        subprocess.run(['gh', 'api', '-H', 'Accept: application/octet-stream',
                        f"repos/{repository}/releases/assets/{asset['id']}"], stdout=output, check=True)
    if transport.digest(destination) != expected:
        raise ValueError('Released provenance asset checksum differs')
    return destination


def json_asset(record, name, destination, transport):
    return json.loads(release_asset(REPOSITORY, record, name, destination, transport).read_text())


def previous_full_release(source, transport, channel="stable", target_tag=None):
    pages = json.loads(subprocess.check_output(['gh', 'api', '--paginate', '--slurp',
                                              f'repos/{REPOSITORY}/releases?per_page=100']))
    records = [record for page in pages for record in page if record['tag_name'] != target_tag
               and any(asset['name'] == f"k2-unlocked-{record['tag_name']}.zip" for asset in record['assets'])]
    for record in sorted(records, key=lambda row: row['created_at'], reverse=True):
        if record['prerelease']:
            if channel == 'stable' or not re.search(rf'-{channel}\.[0-9]+$', record['tag_name']):
                continue
        elif record['draft']:
            continue
        if record['draft']:
            revision = record['target_commitish']
            if not re.fullmatch(r'[0-9a-f]{40}', revision) or not any(
                    asset['name'] == 'apk-feed-manifest.json' for asset in record['assets']):
                continue
        else:
            revision = transport.github_json(REPOSITORY, 'commits/' + record['tag_name'])['sha']
        if transport.service_source_contains(REPOSITORY, revision, source):
            return {'release': record, 'source': revision}
    return None


def legacy_sources(inputs):
    return {'_source_revisions': {entry['repository']: entry['revision']
            for role, entry in inputs['artifacts'].items() if role not in {'kernel', 'platform-tools', 'apk-feed'}}}


def previous_feed(previous, destination, transport, gate):
    if previous is None:
        return None
    record = previous['release']
    names = {asset['name'] for asset in record['assets']}
    if 'apk-feed-manifest.json' in names:
        return json_asset(record, 'apk-feed-manifest.json', destination / 'previous-feed.json', transport)
    if 'assembly-inputs.json' not in names:
        raise ValueError('Prior full firmware lacks verifiable assembly provenance for combined notes')
    inputs = json_asset(record, 'assembly-inputs.json', destination / 'previous-inputs.json', transport)
    if 'apk-feed' not in inputs['artifacts']:
        return legacy_sources(inputs)
    config = transport.github_json(REPOSITORY, f"contents/config/apk-feeds.json?ref={record['tag_name']}")
    registry = json.loads(base64.b64decode(config['content']))
    selected = [entry for channel in RELEASE_CHANNELS for entry in channel_entries(registry, channel).values()
                if entry['sha256'] == inputs['artifacts']['apk-feed']['sha256']]
    if len(selected) != 1:
        raise ValueError('Prior firmware feed differs from its approved registry')
    releases = json.loads(subprocess.check_output(['gh', 'api', '--paginate', '--slurp',
                                                  f'repos/{gate.FEED}/releases?per_page=100']))
    matches = [release for page in releases for release in page if release['tag_name'] == selected[0]['release_tag']]
    if len(matches) != 1:
        raise ValueError('Prior firmware feed release is unavailable')
    bundle = release_asset(gate.FEED, matches[0], 'apk-feed.tar.gz', destination / 'previous-feed.tar.gz', transport)
    if transport.digest(bundle) != inputs['artifacts']['apk-feed']['sha256']:
        raise ValueError('Prior firmware feed bytes differ from the assembled input')
    return gate.signed_manifest(bundle)


def verify_root_receipts(destination, filename, transport):
    inputs = json.loads((destination / 'assembly-inputs.json').read_text())
    validated = json.loads((destination / 'rootfs-validation.json').read_text())
    slot = json.loads((destination / 'slot-validation.json').read_text())
    checksum = manifest_digest(inputs)
    if (validated.get('schema') != 1 or validated.get('inputs_sha256') != checksum
            or slot.get('inputs_sha256') != checksum or slot.get('layout') != 'squashfs-overlay'
            or slot.get('assembled_rootfs_sha256') != validated.get('rootfs_sha256')):
        raise ValueError('Firmware validation receipts differ from the actual assembly inputs')
    with zipfile.ZipFile(destination / filename) as archive:
        files = transport.members(archive)
        manifest = transport.read_json(archive, files, 'manifest.json')
        if (manifest.get('profile') != 'firmware' or manifest.get('assembly_inputs') != inputs
                or manifest.get('assembly_inputs_sha256') != checksum
                or set(manifest.get('files', {})) != {'boot.img', 'rootfs.ext4'}
                or manifest['files']['rootfs.ext4'] != slot.get('rootfs_sha256')):
            raise ValueError('Packaged firmware differs from its validated assembly receipts')
        for name, expected in manifest['files'].items():
            if hashlib.file_digest(archive.open(files[name]), 'sha256').hexdigest() != expected:
                raise ValueError('Packaged firmware member checksum differs')


def stage_root(plan, assembly_zip, destination, notes, transport):
    if not plan['selection']['full_firmware']:
        return None
    version = plan['identity']['version']
    firmware = f'k2-unlocked-v{version}.zip'
    required = {firmware, firmware + '.sha256', 'assembly-inputs.json', 'candidate-selection.json',
                'release-identity.json', 'distribution-notes.md', 'rootfs-validation.json', 'slot-validation.json',
                'updater.cpio.gz'}
    destination.mkdir()
    with zipfile.ZipFile(assembly_zip) as archive:
        files = transport.members(archive)
        # Candidates assembled before the public asset rename keep their original bytes.
        if 'installer.cpio.gz' in files and 'updater.cpio.gz' not in files:
            files['updater.cpio.gz'] = files.pop('installer.cpio.gz')
        missing = sorted(required - files.keys())
        unexpected = sorted(files.keys() - required)
        if missing or unexpected:
            raise ValueError(
                f'Full firmware candidate has incomplete or unexpected assets: '
                f'missing={missing}, unexpected={unexpected}'
            )
        for name in required:
            with archive.open(files[name]) as incoming, (destination / name).open('xb') as output:
                shutil.copyfileobj(incoming, output)
    expected = (destination / (firmware + '.sha256')).read_text().strip().split()
    if len(expected) != 2 or expected[1] != firmware or expected[0] != transport.digest(destination / firmware):
        raise ValueError('Firmware ZIP differs from its exact assembly checksum')
    verify_root_receipts(destination, firmware, transport)
    # These records validate the assembly, but later release requests do not
    # consume them from GitHub Releases. Keep them in the immutable CI artifact.
    for name in ('candidate-selection.json', 'distribution-notes.md',
                 'rootfs-validation.json', 'slot-validation.json'):
        (destination / name).unlink()
    (destination / 'release-notes.md').write_bytes(notes)
    return destination


def stage_feed(plan, bundle, manifest, destination, notes, transport):
    if not plan['selection']['release_feed']:
        return None
    selected = plan['selection']['feed']
    if selected['source']['repository'] != 'carmanspb/k2-unlocked-package-feed':
        raise ValueError('Only a new Feed preparation may publish a Feed release')
    _, platform, _ = parse_tag(selected['release_tag'])
    if platform != plan['selection']['platform']['version'] or transport.digest(bundle) != selected['bundle_sha256']:
        raise ValueError('Feed release tag or bundle differs from the approved Platform selection')
    destination.mkdir()
    shutil.copyfile(bundle, destination / 'apk-feed.tar.gz')
    (destination / 'apk-feed.tar.gz.sha256').write_text(selected['bundle_sha256'] + '  apk-feed.tar.gz\n')
    (destination / 'apk-feed-manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
    (destination / 'release-notes.md').write_bytes(notes)
    return destination


def release_record(repository, tag, source, asset_digest, assets, channel, transport):
    return {'repository': repository, 'tag': tag, 'source': {'sha256': asset_digest, 'source_commit': source},
            'release_required': True, 'tags': {tag: source}, 'channel': channel, 'assets': str(assets),
            'checksums': {path.name: transport.digest(path) for path in assets.iterdir()}}
