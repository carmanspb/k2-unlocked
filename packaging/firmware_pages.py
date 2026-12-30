"""Stage signed on-printer firmware metadata for selected Pages channels."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from firmware_installer import PUBLIC, digest, sign
from firmware_version import FIRMWARE_TAG, read_release_json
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
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--channel', action='append', choices=CHANNELS, required=True)
    args = parser.parse_args()
    stage(args.site, channels=args.channel)
