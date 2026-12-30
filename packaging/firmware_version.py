"""Calculate the firmware version from repository changes and verified package versions."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

VERSION = re.compile(
    r'(\d+)\.(\d+)\.(\d+)(?:(?:-|-?_|\.)(alpha|beta|pre|rc)\.?\d+)?(?:-r(\d+))?'
)
FIRMWARE_TAG = re.compile(r'v(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta)\.([1-9][0-9]*))?')
SHA = re.compile(r'[0-9a-f]{40}')


def parts(version):
    match = VERSION.fullmatch(version)
    if not match:
        raise ValueError(f'Invalid component version: {version}')
    return (*map(int, match.groups()[:3]), int(match[5] or 0))


def snapshot(manifest):
    return {'platform': manifest['platform_version'],
            'packages': {name: package['version'] for name, package in manifest['packages'].items()}}


def bump(base, before, after):
    old = {'platform': before['platform'], **before['packages']}
    new = {'platform': after['platform'], **after['packages']}
    severity = 1 if set(old) - set(new) else 2 if set(new) - set(old) else 4
    for name in old.keys() & new.keys():
        a, b = parts(old[name]), parts(new[name])
        if a == b or (a[:3] == b[:3] and VERSION.fullmatch(old[name])[4] != VERSION.fullmatch(new[name])[4]):
            # A channel promotion can reset the APK revision.
            continue
        if b[:3] < a[:3]:
            raise ValueError(f'Component {name} would downgrade from {old[name]} to {new[name]}')
        change = next(index for index, pair in enumerate(zip(a, b), 1) if pair[0] != pair[1])
        # An application can change its own API without breaking firmware
        # upgrades. Platform majors and package removals still count as major.
        if name != 'platform' and change == 1:
            change = 2
        severity = min(severity, 3, change)
    version = list(parts(base)[:3])
    if severity <= 3:
        pos = min(severity, 3) - 1
        version[pos] += 1
        version[pos + 1:] = [0] * (2 - pos)
    return tuple(version)


def read_release_json(repository, asset):
    if not 0 < asset['size'] <= 4 * 1024 * 1024:
        raise ValueError('Invalid firmware baseline metadata size')
    data = subprocess.check_output(['gh', 'api', '-H', 'Accept: application/octet-stream',
                                    f"repos/{repository}/releases/assets/{asset['id']}"])
    if len(data) != asset['size'] or 'sha256:' + hashlib.sha256(data).hexdigest() != asset.get('digest'):
        raise ValueError('Firmware baseline metadata checksum differs')
    return json.loads(data)


def stable_history(record, resolve_tag):
    """A previously published draft is history only while its original tag still matches."""
    if record['prerelease'] or not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', record['tag_name']):
        return False
    if not record['draft']:
        return True
    if not record.get('published_at'):
        return False
    target = record['target_commitish']
    if not SHA.fullmatch(target) or resolve_tag(record['tag_name']) != target:
        raise ValueError(f"Formerly published firmware {record['tag_name']} differs from its tag")
    return True


def firmware_baseline(repository, source):
    lines = subprocess.check_output([
        'gh', 'api', '--paginate', f'repos/{repository}/releases?per_page=100', '--jq', '.[] | @json',
    ], text=True)

    def local_tag(tag):
        return subprocess.check_output(['git', 'rev-parse', '--verify', f'{tag}^{{commit}}'], text=True).strip()

    releases = []
    seen = set()
    for line in lines.splitlines():
        release = json.loads(line)
        tag = release['tag_name']
        match = FIRMWARE_TAG.fullmatch(tag)
        if not match:
            continue
        channel = match[4] or 'stable'
        if release['prerelease'] != (channel != 'stable') or (channel == 'stable' and not stable_history(release, local_tag)):
            continue
        firmware = f'k2-unlocked-{tag}.zip'
        assets = {asset['name']: asset for asset in release['assets']}
        required = {firmware, firmware + '.sha256', 'assembly-inputs.json',
                    'apk-feed-manifest.json', 'release-identity.json'}
        if not required <= assets.keys():
            continue
        if tag in seen:
            raise ValueError(f'Multiple complete firmware releases use {tag}')
        seen.add(tag)
        order = (*map(int, match.groups()[:3]), {'alpha': 0, 'beta': 1, 'stable': 2}[channel],
                 int(match[5] or 0))
        releases.append((order, tag, channel, assets, release))

    for _, tag, channel, assets, release in sorted(releases, key=lambda item: item[0], reverse=True):
        identity = read_release_json(repository, assets['release-identity.json'])
        commit = identity.get('source_commit', '')
        if (identity.get('repository') != repository or identity.get('tag') != tag
                or identity.get('version') != tag[1:] or identity.get('channel') != channel
                or not SHA.fullmatch(commit)
                or (channel == 'stable' and release['draft'] and commit != release['target_commitish'])):
            raise ValueError(f'Firmware baseline identity differs for {tag}')
        ancestor = subprocess.run(['git', 'merge-base', '--is-ancestor', commit, source],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if ancestor.returncode == 0:
            return identity, snapshot(read_release_json(repository, assets['apk-feed-manifest.json']))
    return None


def select_version(calculated, previous, baseline, candidate, source, checksum):
    base = parts(calculated)[:3]
    existing = ''
    if baseline:
        identity, before = baseline
        previous = '.'.join(map(str, parts(identity['version'])[:3]))
        if (identity['source_commit'] == source and identity.get('candidate_sha256') == checksum
                and identity['channel'] == candidate['channel']):
            base = parts(previous)[:3]
            existing = identity['version']
        else:
            base = max(base, bump(previous, before, candidate['version_inputs']))
    return {'version': '.'.join(map(str, base)), 'previous-version': previous, 'existing-version': existing}


def main():
    payload = Path('config/release-candidate.json').read_bytes()
    source = os.environ.get('ASSEMBLY_SOURCE_SHA', os.environ['GITHUB_SHA'])
    baseline = firmware_baseline(os.environ['GITHUB_REPOSITORY'], source)
    selected = select_version(os.environ['CALCULATED_VERSION'], os.environ['PREVIOUS_VERSION'], baseline,
                              json.loads(payload), source, hashlib.sha256(payload).hexdigest())
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        for key, value in selected.items():
            output.write(f'{key}={value}\n')


if __name__ == '__main__':
    main()
