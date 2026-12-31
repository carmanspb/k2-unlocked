"""Stage signed on-printer firmware metadata for selected Pages channels."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from firmware_installer import PUBLIC, digest, sign
from firmware_version import FIRMWARE_TAG, read_release_json
from release_candidate_identity import request_active, request_reference
from verify_trial_inputs import manifest_digest

REPO = 'carmanspb/k2-unlocked'
UPDATER = 'updater.cpio.gz'
CHANNELS = ('stable', 'alpha', 'beta')


def published():
    lines = subprocess.check_output([
        'gh', 'api', '--paginate', f'repos/{REPO}/releases?per_page=100', '--jq', '.[] | @json',
    ], text=True)
    return [json.loads(line) for line in lines.splitlines()]


def select(releases, channels):
    latest, legacy = {}, {}
    for release in releases:
        tag = release['tag_name']
        match = FIRMWARE_TAG.fullmatch(tag)
        if release['draft'] or not match:
            continue
        channel = match[4] or 'stable'
        if release['prerelease'] != (channel != 'stable'):
            continue
        assets = {item['name']: item for item in release['assets']}
        archive = f'k2-unlocked-{tag}.zip'
        if UPDATER not in assets:
            # Manual-only images can identify older installations by assembly digest.
            if archive in assets and 'assembly-inputs.json' in assets:
                legacy[tag[1:]] = assets['assembly-inputs.json']
            continue
        if channel not in channels:
            continue
        if archive not in assets:
            raise ValueError(f'{tag} has an updater without its firmware ZIP')
        order = (*map(int, match.groups()[:3]), int(match[5] or 0))
        if channel not in latest or order > latest[channel][0]:
            latest[channel] = (order, archive, assets, release.get('body') or '')
    return latest, legacy


def require_publication(releases, channels, expected_tag='', expected_channel='all'):
    """Block advancing a site's feeds while a newer firmware is still a draft."""
    latest, _ = select(releases, channels)
    for release in releases:
        match = FIRMWARE_TAG.fullmatch(release['tag_name'])
        if not match or not release['draft'] or release.get('published_at'):
            continue  # Withdrawn historical releases are not pending decisions.
        channel = match[4] or 'stable'
        if channel not in channels:
            continue
        order = (*map(int, match.groups()[:3]), int(match[5] or 0))
        if channel not in latest or order >= latest[channel][0]:
            raise ValueError(f"Publish {release['tag_name']} manually before deploying Pages")
    if expected_tag:
        match = FIRMWARE_TAG.fullmatch(expected_tag)
        channel = (match[4] or 'stable') if match else None
        if channel not in channels or expected_channel not in ('all', channel):
            raise ValueError('The selected release tag is for another channel')
        if channel not in latest or latest[channel][1] != f'k2-unlocked-{expected_tag}.zip':
            raise ValueError('The selected firmware release must be the latest published release for its channel')


def check_publication(candidate_path, channels, expected_tag='', expected_channel='all'):
    candidate = None
    if candidate_path.is_file():
        raw = candidate_path.read_bytes()
        candidate = json.loads(raw)
        if candidate['channel'] in channels and request_active(
                candidate, lambda run_id: request_reference(REPO, run_id)):
            raise ValueError('Wait for the selected release request to finish before deploying Pages')
    releases = published()
    require_publication(releases, channels, expected_tag, expected_channel)
    if candidate and candidate['channel'] in channels and candidate.get('full_firmware'):
        channel = candidate['channel']
        latest, _ = select(releases, channels)
        def matches_selection(tag, assets):
            if 'release-identity.json' not in assets:
                return False
            identity = read_release_json(REPO, assets['release-identity.json'])
            return (identity.get('tag') == tag and identity.get('channel') == channel
                    and identity.get('request_id') == candidate['orchestration']['request_id']
                    and identity.get('candidate_sha256') == hashlib.sha256(raw).hexdigest())

        if channel in latest:
            _, archive, assets, _ = latest[channel]
            tag = archive.removeprefix('k2-unlocked-').removesuffix('.zip')
            if matches_selection(tag, assets):
                return
        # A previously published release can be withdrawn after its request
        # completes. Only its exact archived identity permits fallback; an
        # unrelated historical draft or a never-published draft cannot.
        for release in releases:
            tag = release['tag_name']
            match = FIRMWARE_TAG.fullmatch(tag)
            if (not match or (match[4] or 'stable') != channel
                    or not release['draft'] or not release.get('published_at')
                    or release['prerelease'] != (channel != 'stable')):
                continue
            assets = {asset['name']: asset for asset in release['assets']}
            if matches_selection(tag, assets):
                return
        raise ValueError('The latest published firmware does not identify the selected release request')


def download(asset, path, limit):
    if asset['state'] != 'uploaded' or not 0 < asset['size'] <= limit:
        raise ValueError(f'Invalid release asset: {path.name}')
    with path.open('xb') as output:
        subprocess.run(['gh', 'api', '-H', 'Accept: application/octet-stream',
                        f"repos/{REPO}/releases/assets/{asset['id']}"], stdout=output, check=True)
    if path.stat().st_size != asset['size'] or 'sha256:' + digest(path) != asset.get('digest'):
        raise ValueError(f'Release asset checksum mismatch: {path.name}')


def stage(site, public=PUBLIC, *, channels=('stable',)):
    secret = os.environ.pop('APK_SIGNING_PRIVATE_KEY', '')
    if not channels or not set(channels) <= set(CHANNELS):
        raise ValueError('Select valid firmware metadata channels')
    latest, legacy = select(published(), channels)
    if not latest:
        print('No published firmware with an updater. Skipping firmware metadata.')
        return
    if not secret:
        raise ValueError('Configure APK_SIGNING_PRIVATE_KEY in the github-pages environment')
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        history = root / 'history.json'
        if legacy:
            versions = {}
            for version, asset in legacy.items():
                checksum = manifest_digest(read_release_json(REPO, asset))
                if versions.setdefault(checksum, version) != version:
                    raise ValueError('Ambiguous legacy firmware assembly')
            history.write_text(json.dumps(versions))
        key = root / 'signing.pem'
        key.touch(mode=0o600)
        key.write_text(secret)
        for channel, (_, archive, assets, notes) in latest.items():
            work = root / channel
            work.mkdir()
            download(assets[archive], work / archive, 384 << 20)
            download(assets[UPDATER], work / UPDATER, 64 << 20)
            if notes:
                (work / 'release-notes.md').write_text(notes)
            destination = site / 'firmware'
            if channel != 'stable':
                destination /= channel
            sign(work, destination, key, history if legacy else None, public)
            print(f'Staged {channel} firmware metadata for {archive}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path)
    parser.add_argument('--check-publication', type=Path, metavar='CANDIDATE')
    parser.add_argument('--expected-tag', default='')
    parser.add_argument('--expected-channel', choices=('all', *CHANNELS), default='all')
    parser.add_argument('--channel', action='append', choices=CHANNELS, required=True)
    args = parser.parse_args()
    if args.check_publication:
        check_publication(args.check_publication, args.channel, args.expected_tag, args.expected_channel)
    elif args.site:
        stage(args.site, channels=args.channel)
    else:
        parser.error('Choose --site or --check-publication')
