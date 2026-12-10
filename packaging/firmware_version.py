"""Calculate the firmware version from repository changes and verified package versions."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

VERSION = re.compile(r'(\d+)\.(\d+)\.(\d+)(?:(?:-|-?_|\.)(?:alpha|beta|pre|rc)\.?\d+)?(?:-r(\d+))?')


def parts(version):
    match = VERSION.fullmatch(version)
    if not match:
        raise ValueError(f'Invalid component version: {version}')
    return tuple(map(int, match.groups(default='0')))


def snapshot(manifest):
    return {'platform': manifest['platform_version'],
            'packages': {name: package['version'] for name, package in manifest['packages'].items()}}


def bump(base, before, after):
    old = {'platform': before['platform'], **before['packages']}
    new = {'platform': after['platform'], **after['packages']}
    severity = 1 if set(old) - set(new) else 2 if set(new) - set(old) else 4
    for name in old.keys() & new.keys():
        a, b = parts(old[name]), parts(new[name])
        if a == b:
            continue
        if b[:3] < a[:3]:
            raise ValueError(f'Component {name} would downgrade from {old[name]} to {new[name]}')
        severity = min(severity, 3, next(index for index, pair in enumerate(zip(a, b), 1) if pair[0] != pair[1]))
    version = list(parts(base)[:3])
    if severity <= 3:
        pos = min(severity, 3) - 1
        version[pos] += 1
        version[pos + 1:] = [0] * (2 - pos)
    return tuple(version)


def released_snapshot(repository, tag):
    lines = subprocess.check_output(['gh', 'api', '--paginate',
                                     f'repos/{repository}/releases?per_page=100',
                                     '--jq', '.[] | @json'], text=True)
    matches = [record for line in lines.splitlines() if (record := json.loads(line))['tag_name'] == tag]
    if len(matches) != 1:
        raise ValueError(f'Expected one full firmware baseline release for {tag}')
    assets = [asset for asset in matches[0]['assets'] if asset['name'] == 'apk-feed-manifest.json']
    if len(assets) != 1:
        raise ValueError(f'Baseline {tag} lacks its feed manifest')
    asset, = assets
    if not 0 < asset['size'] <= 4 * 1024 * 1024:
        raise ValueError('Invalid baseline manifest size')
    data = subprocess.check_output(['gh', 'api', '-H', 'Accept: application/octet-stream',
                                    f"repos/{repository}/releases/assets/{asset['id']}"])
    if len(data) != asset['size'] or 'sha256:' + hashlib.sha256(data).hexdigest() != asset.get('digest'):
        raise ValueError('Baseline manifest checksum differs')
    return snapshot(json.loads(data))


def main():
    candidate = json.loads(Path('config/release-candidate.json').read_text())
    previous = os.environ['PREVIOUS_VERSION']
    calculated = parts(os.environ['CALCULATED_VERSION'])[:3]
    if previous:
        before = released_snapshot(os.environ['GITHUB_REPOSITORY'], os.environ['ANCHOR_TAG'] or 'v' + previous)
        calculated = max(calculated, bump(previous, before, candidate['version_inputs']))
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        output.write('version=' + '.'.join(map(str, calculated)) + '\n')


if __name__ == '__main__':
    main()
