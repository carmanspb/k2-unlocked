"""Verify prepared release inputs before proposing their integration into develop."""

import argparse
import base64
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote

import apk_feed
from firmware_version import snapshot
from prepare_candidate_inputs import candidate_version, prepare
from prepare_ota import require
from release_candidate_identity import request_active, request_reference


def proposed_registry(candidate, registry):
    candidate_version(candidate, required=False)
    feed = candidate['feed']
    major, version, number = apk_feed.parse_tag(feed['release_tag'])
    require(version == candidate['platform']['version'], 'Feed tag differs from selected Platform')
    require(isinstance(feed['bundle_sha256'], str) and apk_feed.HASH.fullmatch(feed['bundle_sha256']),
            'Expected an exact signed bundle checksum')
    entries = apk_feed.channel_entries(registry, candidate['channel'])
    require(not entries or int(major) >= max(map(int, entries)),
            'Only the newest Platform major receives new feed updates')
    previous = entries.get(major)
    if previous:
        previous_number = apk_feed.parse_tag(previous['release_tag'])[2]
        require(number > previous_number or (number == previous_number
                and previous.get('release_tag') == feed['release_tag']
                and previous.get('sha256') == feed['bundle_sha256']),
                'Candidate feed must advance the approved snapshot or match it exactly')
    proposed = copy.deepcopy(registry)
    if candidate['channel'] == 'stable':
        target = proposed['channels']
    else:
        target = proposed.setdefault('prerelease_channels', {}).setdefault(candidate['channel'], {})
    entry = {'release_tag': feed['release_tag'], 'sha256': feed['bundle_sha256']}
    if 'repository_scope' in feed:
        entry['repository_scope'] = feed['repository_scope']
    path = apk_feed.repository_path(candidate['channel'], entry)
    if previous and previous.get('repository_scope') == 'platform':
        require(entry.get('repository_scope') == 'platform', 'Cannot return a testing feed to a shared major URL')
    if previous and candidate['channel'] != 'stable' and path != apk_feed.repository_path(candidate['channel'], previous):
        archived = proposed.setdefault('prerelease_archives', {}).setdefault(candidate['channel'], {})
        previous_path = apk_feed.repository_path(candidate['channel'], previous)
        require(previous_path not in archived or archived[previous_path] == previous,
                'Cannot overwrite a frozen testing feed')
        archived[previous_path] = copy.deepcopy(previous)
    require(path not in proposed.get('prerelease_archives', {}).get(candidate['channel'], {}),
            'Cannot update a frozen testing Platform repository')
    if (previous and candidate['channel'] != 'stable' and
            path == apk_feed.repository_path(candidate['channel'], previous) and
            previous.get('retain_for_migration') is True):
        entry['retain_for_migration'] = True
    target[major] = entry
    if 'source' in feed:
        target[major]['source'] = copy.deepcopy(feed.get('origin_source', feed['source']))
    if 'source' in candidate['platform'] or 'release_tag' in candidate['platform']:
        target[major]['platform'] = copy.deepcopy(candidate['platform'])
    apk_feed.trim_testing_archives(proposed, candidate['channel'])
    return proposed


def verify_proposal(candidate, registry_path, output, base_commit, transport):
    require(re.fullmatch(r'[0-9a-f]{40}', base_commit), 'Expected an exact develop base commit')
    require(not output.exists(), 'Use a fresh verified proposal directory')
    require(request_active(candidate, lambda run_id: request_reference('carmanspb/k2-unlocked', run_id)),
            'This release request is already complete or cancelled')
    registry = proposed_registry(candidate, apk_feed.load_registry(registry_path))
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        inputs = prepare(candidate, root / 'artifacts', root / 'assembly-inputs.json', transport,
                         registry=registry)
        feed = root / 'artifacts/apk-feed.tar.gz'
        manifest = apk_feed.unpack(feed, root / 'verified-feed', candidate['platform']['version'],
                                   candidate['feed']['bundle_sha256'])
        apk_feed.validate_repository_scope(manifest,
            apk_feed.channel_entries(registry, candidate['channel'])[candidate['platform']['version'].split('.')[0]],
            candidate['channel'])
        reused = (candidate.get('release_feed') is False
                  and candidate['feed'].get('source', {}).get('repository') == 'carmanspb/k2-unlocked')
        require(reused or manifest.get('candidate_channel') == candidate['channel'],
                'Signed feed channel differs from selected release channel')
        require(candidate['channel'] != 'stable' or not any(re.search(r'_(?:alpha|beta|pre|rc)', package['version'])
                for package in manifest['packages'].values()), 'Stable firmware cannot contain prerelease packages')
        require(apk_feed.valid_inventory(manifest['packages']),
                'Candidate feed lacks the complete firmware package inventory')
        require(manifest['platform_rootfs_sha256'] == inputs['artifacts']['platform']['sha256'],
                'Candidate feed was validated against a different Platform rootfs')
        apk_feed.verify_signatures(root / 'verified-feed', manifest, registry['signing_key_sha256'])
        candidate = {**candidate, 'version_inputs': snapshot(manifest)}
        output.mkdir(parents=True)
        shutil.copytree(root / 'artifacts', output / 'prepared-inputs')
        (output / 'prepared-inputs/assembly-inputs.json').write_text(json.dumps(inputs, indent=2, sort_keys=True) + '\n')
        original = {key: value for key, value in candidate.items() if key != 'prepared_inputs'}
        (output / 'prepared-inputs/candidate-request.json').write_text(json.dumps(original, indent=2, sort_keys=True) + '\n')
    # Write the reviewable proposal only after every verification succeeds.
    for name, value in [('apk-feeds.json', registry), ('release-candidate.json', candidate),
                        ('verification.json', {'schema_version': 1, 'base_commit': base_commit,
                                               'base_files': {name: apk_feed.digest(registry_path.with_name(name))
                                                              if registry_path.with_name(name).exists() else None
                                                              for name in ('apk-feeds.json', 'release-candidate.json')},
                                               'assembly_inputs': inputs})]:
        (output / name).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def verify_restored_request(candidate, requested):
    """Compare the original request without discarding verified derived fields."""
    original = {key: value for key, value in candidate.items()
                if key not in {'prepared_inputs', 'version_inputs'}}
    require(original == requested, 'The restored proposal differs from the complete requested selection')


def bind_prepared_inputs(verified, source):
    require(source['repository'] == 'carmanspb/k2-unlocked' and source['branch'] == 'main'
            and source['workflow'] == '.github/workflows/propose-release-candidate.yml',
            'Bind only the trusted proposal input artifact')
    candidate_path = verified / 'release-candidate.json'
    candidate = json.loads(candidate_path.read_text())
    candidate['prepared_inputs'] = source
    candidate_path.write_text(json.dumps(candidate, indent=2, sort_keys=True) + '\n')


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def pending_proposal(candidate):
    repository = 'carmanspb/k2-unlocked'
    response = command('gh', 'api', '--paginate', f'repos/{repository}/pulls?state=open&base=develop&per_page=100',
                       '--jq', '.[] | @json')
    for line in response.splitlines():
        pull = json.loads(line)
        if (pull['head'].get('repo') or {}).get('full_name') != repository:
            continue
        branch = pull['head']['ref']
        if branch.startswith('repo/approve-apk-feed-'):
            raise ValueError('Review the open APK feed integration PR before preparing another')
        if not branch.startswith('repo/release-candidate-'):
            continue
        record = json.loads(command('gh', 'api',
            f'repos/{repository}/contents/config/release-candidate.json?ref={quote(branch, safe="")}'))
        existing = json.loads(base64.b64decode(record['content']))
        require(existing == candidate, 'A different release candidate integration PR is already open')
        return f'https://github.com/{repository}/pull/{pull["number"]}'
    return None


def publish_proposal(verified, checkout, branch):
    require(re.fullmatch(r'repo/release-candidate-[1-9][0-9]*-[1-9][0-9]*', branch),
            'Use the workflow run and attempt for the integration branch')
    candidate = json.loads((verified / 'release-candidate.json').read_text())
    candidate_version(candidate, required=False)
    require(request_active(candidate, lambda run_id: request_reference('carmanspb/k2-unlocked', run_id)),
            'This release request is already complete or cancelled')
    pending = pending_proposal(candidate)
    if pending:
        return pending
    receipt = json.loads((verified / 'verification.json').read_text())
    if all((checkout / 'config' / name).exists() and (checkout / 'config' / name).read_bytes() == (verified / name).read_bytes()
           for name in ('apk-feeds.json', 'release-candidate.json')):
        return ''
    if command('git', '-C', str(checkout), 'rev-parse', 'HEAD') != receipt['base_commit']:
        expected = receipt.get('base_files')
        current = {name: apk_feed.digest(checkout / 'config' / name) if (checkout / 'config' / name).exists() else None
                   for name in ('apk-feeds.json', 'release-candidate.json')}
        require(expected is not None and current == expected,
                'Develop advanced with different feed configuration; start fresh preparation')
    require(not command('git', '-C', str(checkout), 'status', '--porcelain'),
            'Use a clean develop checkout for integration')
    for name in ('apk-feeds.json', 'release-candidate.json'):
        shutil.copyfile(verified / name, checkout / 'config' / name)
    if not command('git', '-C', str(checkout), 'status', '--porcelain'):
        return ''
    for key, value in [('user.name', 'github-actions[bot]'),
                       ('user.email', '41898282+github-actions[bot]@users.noreply.github.com')]:
        command('git', '-C', str(checkout), 'config', key, value)
    command('git', '-C', str(checkout), 'switch', '-c', branch)
    command('git', '-C', str(checkout), 'add', 'config/apk-feeds.json', 'config/release-candidate.json')
    command('git', '-C', str(checkout), 'commit', '-m', 'chore: integrate verified release candidate')
    command('git', '-C', str(checkout), 'push', 'origin', branch)
    return command('gh', 'pr', 'create', '--repo', 'carmanspb/k2-unlocked', '--base', 'develop',
                   '--head', branch, '--label', 'repository',
                   '--title', f'chore: integrate {candidate["channel"]} release candidate',
                   '--body', 'Verified the signed APK feed, complete package inventory, selected Platform inputs, '
                   'and immutable preparation artifact identities. Review both config files before merging. '
                   'Merging starts candidate package validation or full firmware assembly. '
                   'GitHub Pages publication remains a separate manual action.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    verify = commands.add_parser('verify')
    verify.add_argument('--candidate', required=True, type=Path)
    verify.add_argument('--registry', required=True, type=Path)
    verify.add_argument('--output', required=True, type=Path)
    verify.add_argument('--base-commit', required=True)
    publish = commands.add_parser('publish')
    publish.add_argument('--verified', required=True, type=Path)
    publish.add_argument('--checkout', required=True, type=Path)
    publish.add_argument('--branch', required=True)
    args = parser.parse_args()
    if args.mode == 'verify':
        import candidate_sources
        verify_proposal(json.loads(args.candidate.read_text()), args.registry, args.output,
                        args.base_commit, candidate_sources)
    else:
        print(publish_proposal(args.verified, args.checkout, args.branch))
