"""Select a complete release from reviewed feed inputs and exact preparation runs."""

import argparse
import copy
from functools import partial
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib
import zipfile

import apk_feed
from firmware_version import FIRMWARE_TAG, stable_history
from prepare_candidate_inputs import validate_platform_manifest
from prepare_ota import require
from release_request_lock import delete_owned_ref

REPOSITORY = 'carmanspb/k2-unlocked'
PLATFORM = 'k2-unlocked-platform'
FEED = 'k2-unlocked-package-feed'
OPTIONS = {name.removeprefix('k2-unlocked-'): name for name in (
    'k2-unlocked-camera', 'k2-unlocked-config', 'k2-unlocked-creality-bridge',
    'k2-unlocked-fluidd', 'k2-unlocked-hardware-bus', 'k2-unlocked-klipper', 'k2-unlocked-mainsail',
    'k2-unlocked-moonraker', 'k2-unlocked-platform-services', 'k2-unlocked-touchscreen', 'k2-unlocked-print-watch',
    'k2-unlocked-print-watch-failed-print')}
WORKFLOW = '.github/workflows/prepare-release.yml'


def api(repository, endpoint, payload=None, *, root=False, token=None):
    args = ['gh', 'api', f'repos/{repository}/{endpoint}']
    if payload is not None:
        args += ['--method', 'POST', '--input', '-']
    env = dict(os.environ)
    if root:
        env['GH_TOKEN'] = env['ROOT_TOKEN']
    elif token:
        env['GH_TOKEN'] = token
    return json.loads(subprocess.check_output(args, input=json.dumps(payload) if payload is not None else None,
                                              text=True, env=env))


def normalize_options(options):
    # GitHub omits empty optional string inputs from the workflow inputs context.
    return {'approved-platform-major': '', 'print-watch': False, 'print-watch-failed-print': False, 'hardware-bus': False, **options}


def make_plan(options, projects, run_id, workflow_commit):
    options = normalize_options(options)
    booleans = {'release-all-components', 'platform', 'full-firmware', 'force-rebuild', *OPTIONS}
    require(set(options) == booleans | {'channel', 'approved-platform-major'}, 'Unknown or missing release options')
    require(all(type(options[key]) is bool for key in booleans), 'Use explicit release selection checkboxes')
    require(options['channel'] in {'alpha', 'beta', 'stable'}, 'Select alpha, beta, or stable')
    require(type(run_id) is int and run_id > 0 and re.fullmatch(r'[0-9a-f]{40}', workflow_commit),
            'Use this coordinator workflow run and exact source')
    selected = {project for key, project in OPTIONS.items() if options[key]}
    if options['release-all-components'] or (options['full-firmware'] and not selected):
        selected = set(projects)
    require(selected <= set(projects), 'Selected component is not configured in Package Feed')
    require(selected or options['platform'] or options['full-firmware'], 'Select components, Platform, or full firmware')
    major = options['approved-platform-major']
    require(isinstance(major, str) and (not major or re.fullmatch(r'[1-9][0-9]*\.0\.0', major)),
            'Approve an exact new Platform major such as 2.0.0')
    require(not major or options['platform'], 'Select Platform before approving a Platform major')
    return {'schema_version': 1, 'request_id': run_id, 'workflow_commit': workflow_commit,
            'channel': options['channel'], 'components': sorted(selected), 'platform': options['platform'],
            'full_firmware': options['full-firmware'], 'force_rebuild': options['force-rebuild'],
            'approved_major_version': major, 'options': options}


def acquire_request(plan, request=api):
    prefix = 'refs/heads/repo/release-request-'
    refs = request(REPOSITORY, 'git/matching-refs/heads/repo/release-request-', root=True)
    expected = prefix + str(plan['request_id'])
    for record in refs:
        if record['ref'] != expected:
            identifier = record['ref'].removeprefix(prefix)
            raise ValueError(
                f'Release request is still active: https://github.com/{REPOSITORY}/actions/runs/{identifier}. '
                'Retry that request to keep its exact inputs. To change inputs after all work stops, '
                'run Retire a failed release request with that run ID.'
            )
        require(record['object']['sha'] == plan['workflow_commit'], 'Active request has a different workflow source')
    if not refs:
        request(REPOSITORY, 'git/refs', {'ref': expected, 'sha': plan['workflow_commit']}, root=True)


def finish_noop(plan):
    ref = f'heads/repo/release-request-{plan["request_id"]}'
    current = api(REPOSITORY, f'git/ref/{ref}', root=True)
    require(current['object']['sha'] == plan['workflow_commit'], 'Refusing to delete a changed request reference')
    delete_owned_ref(REPOSITORY, ref, plan['workflow_commit'], os.environ['ROOT_TOKEN'])


def baseline_previous(registry, candidate, major, channel='stable'):
    entry = apk_feed.channel_entries(registry, channel)[major]
    previous = {'release_tag': entry['release_tag'], 'sha256': entry['sha256']}
    if 'repository_scope' in entry:
        previous['repository_scope'] = entry['repository_scope']
    if 'source' in entry:
        previous['source'] = entry['source']
    if candidate and candidate['feed']['release_tag'] == entry['release_tag']:
        require(candidate['feed']['bundle_sha256'] == entry['sha256'], 'Reviewed candidate feed differs from its registry')
        feed = candidate['feed']
        origin = feed.get('origin_source', feed.get('source'))
        if origin and origin.get('repository') == f'carmanspb/{FEED}':
            previous['source'] = origin
    return previous


def baseline_components(manifest, projects):
    result = {}
    packages = manifest.get('candidate_sources', {}).get('packages', {})
    for name, project in projects.items():
        names = project.get('services', [project.get('package')])
        candidates = [packages.get(package, {}).get('candidate_source') for package in names]
        if candidates and all(source is not None and source == candidates[0] for source in candidates):
            result[name] = {**candidates[0], 'fallback_release_tag': manifest['component_releases'][name]}
        else:
            if name not in manifest['component_releases'] and not any(package in manifest['packages'] for package in names):
                continue
            require(name in manifest['component_releases'], f'Approved baseline lacks {name}')
            result[name] = {'release_tag': manifest['component_releases'][name]}
    return result


def history(manifest):
    result = copy.deepcopy(manifest.get('candidate_sources', {}).get('history', {}))
    for name, package in manifest['packages'].items():
        original = manifest.get('candidate_sources', {}).get('packages', {}).get(name)
        if original:
            version, commit = original['version'], original['source_commit']
        else:
            # Legacy feed manifests store the source version in native Alpine notation.
            value = package['inputs']['version']
            match = re.fullmatch(r'(\d+\.\d+\.\d+)(?:_(alpha|beta|pre|rc)(\d*)?)?', value)
            require(match is not None, f'Unsupported legacy source version for {name}')
            version = match[1] + (f'-{match[2]}.{match[3]}' if match[2] and match[3] else f'-{match[2]}' if match[2] else '')
            commit = package['source_commit']
        record = {'version': version, 'source_commit': commit}
        entries = result.setdefault(name, [])
        if record not in entries:
            entries.append(record)
    return result


def package_changes(manifest, packages, version_to_apk):
    for name, package in packages.items():
        prior = manifest['packages'].get(name)
        if prior is None:
            return True
        if (prior['inputs']['source_sha256'] != package['sha256']
                or prior['inputs']['version'] != version_to_apk(package['version'])):
            return True
    return False


def prepared(repository, receipt, project, folder, transport, channel):
    expected_branch = 'main' if channel == 'stable' else 'develop'
    require(receipt['repository'] == repository and receipt['workflow'] == 'prepare-release.yml'
            and receipt['ref'] == expected_branch,
            'Preparation checkpoint differs from selected repository, workflow or channel branch')
    run = transport.github_json(repository, f'actions/runs/{receipt["run_id"]}')
    require(run['head_sha'] == receipt['workflow_commit'] and run['event'] == 'workflow_dispatch'
            and run['head_branch'] == receipt['ref'] and run['path'] == WORKFLOW
            and run['head_repository']['full_name'] == repository, 'Preparation source changed after dispatch')
    expected = 'platform-release-assets' if repository.endswith('/' + PLATFORM) else 'service-release-assets' if 'services' in project else 'component-candidate'
    from candidate_artifacts import EMITTING_JOBS, select_artifact
    record = select_artifact(repository, run, expected, EMITTING_JOBS[expected], request=transport.github_json)
    digest = record['digest']
    require(isinstance(digest, str) and re.fullmatch(r'sha256:[0-9a-f]{64}', digest), 'Preparation lacks an immutable artifact digest')
    workflow = receipt['workflow_commit']
    source = {'repository': repository, 'source_commit': workflow, 'workflow_commit': workflow,
              'branch': receipt['ref'], 'workflow': WORKFLOW, 'run_id': receipt['run_id'],
              'artifact_id': record['id'], 'sha256': digest.removeprefix('sha256:'), 'run_attempt': run['run_attempt']}
    source, archive = transport.download_prepared_candidate(source, project, folder / 'candidate.zip', channel)
    commit = source['source_commit']
    with zipfile.ZipFile(archive) as stream:
        members = transport.members(stream)
        if repository.endswith('/' + PLATFORM):
            manifest = transport.read_json(stream, members, 'distribution-assets.json')
            validate_platform_manifest(manifest, manifest['platform_version'], commit)
            return {'source': source, 'version': manifest['platform_version'],
                    'release_required': manifest['release_required'], 'rootfs_sha256': manifest['files']['rootfs.tar']}
        name = 'services-manifest.json' if 'services' in project else 'component-manifest.json'
        manifest = transport.read_json(stream, members, name)
        metadata = transport.read_json(stream, members, 'release-metadata.json')
        packages = transport.validate_manifest(source, project, manifest, metadata)
        if 'services' in project:
            build = transport.read_json(stream, members, 'candidate-build.json')
            require(build['source_commit'] == commit and build['workflow_commit'] == workflow
                    and build['run_id'] == receipt['run_id'] and build['repository'] == repository,
                    'Service preparation identity differs from selected run')
            required = build['release_required']
        else:
            required = manifest['release_required']
        require(type(required) is bool, 'Preparation must declare whether a release is required')
        return {'source': source, 'packages': packages, 'requires': metadata['requires'], 'release_required': required}


def bootstrap_selection(plan, components, platform, tags, *, next_tag):
    require(plan['platform'] and set(plan['components']) == set(components),
            'An empty channel requires Platform and every component')
    require(platform is not None and type(platform.get('release_required')) is bool,
            'An empty channel requires a verified Platform preparation')
    version = platform['version']
    return {'schema_version': 1, 'channel': plan['channel'],
            'platform': {'version': version, 'source': platform['source']},
            'components': {name: components[name]['prepared']['source'] for name in sorted(components)},
            'history': {}, 'new_feed': True,
            'orchestration': {'request_id': plan['request_id'], 'workflow_commit': plan['workflow_commit'],
                              'full_firmware': plan['full_firmware'], 'feed_release_tag': next_tag(version, tags),
                              'release_projects': plan['components'],
                              'release_platform': platform['release_required']}}


def prior_requirements(manifest, name, project):
    rows = manifest.get('candidate_sources', {}).get('requires', [])
    if project.get('package') in (apk_feed.BED_DEBRIS_MODEL, apk_feed.FAILED_PRINT_MODEL):
        repo = project['repository'].split('/')[-1]
        allowed = {repo + '/' + project['package']}
        if project['package'] == apk_feed.BED_DEBRIS_MODEL:
            allowed.add(repo)
        return [row for row in rows if row['consumer'] in allowed]
    return [row for row in rows if row['consumer'].split('/')[0] == name]


def select(plan, manifest, baseline_platform, components, prepared_platform, prior_firmware, checkout, previous, tags, *, version_to_apk, next_tag):
    result = {'schema_version': 1, 'channel': plan['channel'], 'platform': copy.deepcopy(baseline_platform),
              'components': baseline_components(manifest, components), 'previous_feed': previous,
              'history': history(manifest)}
    baseline = copy.deepcopy(result)
    changed = False
    for name in plan['components']:
        prepared_component = components[name]['prepared']
        result['components'][name] = prepared_component['source']
        changed |= package_changes(manifest, prepared_component['packages'], version_to_apk)
        prior_requires = prior_requirements(manifest, name, components[name])
        current_requires = prepared_component.get('requires', [])
        changed |= sorted(map(lambda row: json.dumps(row, sort_keys=True), prior_requires)) != sorted(
            map(lambda row: json.dumps(row, sort_keys=True), current_requires))
    publish_platform = False
    if plan['platform']:
        require(type(prepared_platform['release_required']) is bool, 'Platform must declare whether a release is required')
        require(int(prepared_platform['version'].split('.', 1)[0]) >= int(manifest['platform_version'].split('.', 1)[0]),
                'An archived Platform major cannot replace the newest active feed')
        publish_platform = prepared_platform['release_required']
        if plan['channel'] == 'stable':
            version = prepared_platform['version']
            approved = manifest.get('compatible_platforms', {}).get(version)
            if version == manifest['platform_version']:
                approved = manifest['platform_rootfs_sha256']
            actual = prepared_platform['rootfs_sha256']
            require(approved is None or approved == actual,
                    f'Platform {version} rootfs SHA-256 differs from the signed feed. '
                    f'Approved {approved}, prepared {actual}. Restore the verified base or version the changed inputs '
                    'before starting a new request.')
        result['platform'] = {'version': prepared_platform['version'], 'source': prepared_platform['source']}
        changed |= (prepared_platform['version'] != manifest['platform_version']
                    or prepared_platform['rootfs_sha256'] != manifest['platform_rootfs_sha256'])
    full = plan['full_firmware']
    if not changed:
        # Preserve the source descriptors actually present in the unchanged signed feed.
        result = baseline
        if full and prior_firmware:
            identity, inputs = prior_firmware['identity'], prior_firmware['inputs']
            if (identity['channel'] == plan['channel'] and inputs['artifacts']['apk-feed']['sha256'] == previous['sha256']):
                source = identity['source_commit']
                delta = subprocess.run(['git', '-C', str(checkout), 'diff', '--quiet', source, 'HEAD', '--',
                                        'packaging', 'assets/licenses', '.github/actions/assemble-firmware'], check=False)
                if delta.returncode == 0:
                    full = False
                elif delta.returncode != 1:
                    delta.check_returncode()
    if not changed and not full:
        return {'schema_version': 1, 'no_op': True, 'request_id': plan['request_id']}
    feed_tag = next_tag(result['platform']['version'], [*tags, previous['release_tag']]) if changed else previous['release_tag']
    result['orchestration'] = {'request_id': plan['request_id'], 'workflow_commit': plan['workflow_commit'],
                               'full_firmware': full, 'feed_release_tag': feed_tag,
                               'release_projects': plan['components'] if changed else [],
                               'release_platform': bool(changed and publish_platform)}
    result['new_feed'] = bool(changed)
    return result


def previous_firmware(channel):
    env = {**os.environ, 'GH_TOKEN': os.environ['ROOT_TOKEN']}
    releases = [json.loads(line) for line in subprocess.check_output(['gh', 'api', '--paginate',
        f'repos/{REPOSITORY}/releases?per_page=100', '--jq', '.[] | @json'], text=True, env=env).splitlines()]

    def resolve_tag(tag):
        return api(REPOSITORY, 'git/ref/tags/' + tag, root=True)['object']['sha']

    def matches_channel(item):
        if channel == 'stable':
            return stable_history(item, resolve_tag)
        match = FIRMWARE_TAG.fullmatch(item['tag_name'])
        return item['prerelease'] and match is not None and match[4] == channel

    choices = [item for item in releases
               if matches_channel(item)
               and any(asset['name'] == 'release-identity.json' for asset in item['assets'])
               and any(asset['name'] == 'assembly-inputs.json' for asset in item['assets'])]
    for release in sorted(choices, key=lambda item: item['id'], reverse=True):
        with tempfile.TemporaryDirectory() as directory:
            files = {}
            for name in ('release-identity.json', 'assembly-inputs.json'):
                asset = next(item for item in release['assets'] if item['name'] == name)
                path = Path(directory) / name
                env = {**os.environ, 'GH_TOKEN': os.environ['ROOT_TOKEN']}
                with path.open('xb') as output:
                    subprocess.run(['gh', 'api', '-H', 'Accept: application/octet-stream', asset['url']],
                                   stdout=output, check=True, env=env)
                require(asset.get('digest') == 'sha256:' + apk_feed.digest(path), 'Prior firmware receipt checksum differs')
                files[name] = json.loads(path.read_text())
            identity = files['release-identity.json']
            if channel == 'stable' and release['draft']:
                require(identity.get('tag') == release['tag_name'] and identity.get('source_commit') == release['target_commitish'],
                        'Formerly published firmware receipt differs from its tag')
            if channel != 'stable' and not release['draft']:
                require(identity.get('tag') == release['tag_name']
                        and identity.get('version') == release['tag_name'][1:]
                        and identity.get('source_commit') == resolve_tag(release['tag_name']),
                        'Published testing firmware receipt differs from its tag')
            if identity['repository'] == REPOSITORY and identity['channel'] == channel and identity['version']:
                return {'identity': identity, 'inputs': files['assembly-inputs.json']}
    return None


def baseline_configuration(channel, checkout, stable_checkout):
    source = stable_checkout if channel == 'stable' else checkout
    registry = apk_feed.load_registry(source / 'config/apk-feeds.json')
    path = source / 'config/release-candidate.json'
    candidate = json.loads(path.read_text()) if path.exists() else None
    return registry, candidate


def initialize(options, projects, checkout, output, stable_checkout):
    from read_previous_feed import read_previous
    from release_preflight import preflight
    token = os.environ.get('PREFLIGHT_TOKEN')
    check = partial(preflight, api=partial(api, token=token), token=token)
    plan = make_plan(options, projects, int(os.environ['GITHUB_RUN_ID']), os.environ['GITHUB_SHA'])
    registry, candidate = baseline_configuration(plan['channel'], checkout, stable_checkout)
    development = apk_feed.load_registry(checkout / 'config/apk-feeds.json')
    channel = plan['channel']
    entries = apk_feed.channel_entries(registry, channel)
    development_entries = apk_feed.channel_entries(development, channel)
    if not entries:
        require(not development_entries, 'Initial release requires an empty reviewed channel on develop')
        require(plan['platform'] and set(plan['components']) == set(projects),
                'An empty channel requires Platform and every component')
        output.mkdir(parents=True)
        baseline = {'plan': plan, 'manifest': None, 'platform': None, 'previous_feed': None,
                    'active_major': None, 'prior_firmware': None}
        check(plan, projects, None)
        acquire_request(plan)
        (output / 'baseline.json').write_text(json.dumps(baseline, indent=2, sort_keys=True) + '\n')
        return
    # Older major channels stay archived at their last compatible package versions.
    major = max(entries, key=int)
    previous = baseline_previous(registry, candidate, major, channel)
    output.mkdir(parents=True)
    bundle = read_previous(previous, output / 'apk-feed.tar.gz')
    with tempfile.TemporaryDirectory() as directory:
        verified = Path(directory) / 'verified'
        manifest = apk_feed.unpack(bundle, verified, apk_feed.parse_tag(previous['release_tag'])[1], previous['sha256'])
        require(manifest.get('candidate_channel', 'stable') == channel, 'Approved baseline belongs to another release channel')
        apk_feed.verify_signatures(verified, manifest, registry['signing_key_sha256'])
    baseline_platform = candidate['platform'] if candidate and candidate['feed']['release_tag'] == previous['release_tag'] else entries[major].get('platform', {
        'version': manifest['platform_version'], 'release_tag': manifest['platform_release']})
    baseline = {'plan': plan, 'manifest': manifest, 'platform': baseline_platform,
                'previous_feed': previous, 'active_major': max(map(int, development_entries or entries)),
                'prior_firmware': previous_firmware(plan['channel'])}
    # The approved bundle authenticates its own inventory. Select the owners of
    # newly configured packages so the next feed can satisfy today's inventory.
    available = manifest['packages'].keys()
    additions = {name for name, project in projects.items()
                 if set(project.get('services', [project.get('package')])) - available}
    # The first probability model needs the updated Print Watch runner,
    # even when the previous feed already contained the logit-only service.
    if OPTIONS['print-watch-failed-print'] in additions:
        additions.add(OPTIONS['platform-services'])
    if additions:
        plan['components'] = sorted(set(plan['components']) | additions)
    check(plan, projects, manifest, platform=baseline_platform)
    acquire_request(plan)
    (output / 'baseline.json').write_text(json.dumps(baseline, indent=2, sort_keys=True) + '\n')


def receipt_key(project):
    suffix = '-' + project['model'] if 'model' in project else ''
    return project['repository'] + suffix


def collect(baseline, receipts, projects, checkout, tags):
    import candidate_sources
    from build_feed import apk_version
    from next_feed_tag import next_feed_tag
    plan, manifest = baseline['plan'], baseline['manifest']
    expected = {receipt_key(projects[name]) for name in plan['components']}
    if plan['platform']:
        expected.add(f'carmanspb/{PLATFORM}')
    require(set(receipts) == expected, 'Preparation receipts differ from the complete selected batch')
    with tempfile.TemporaryDirectory() as directory:
        platform = None
        for name in plan['components']:
            repository = projects[name]['repository']
            receipt = receipts[receipt_key(projects[name])]
            require(receipt.get('inputs', {}).get('model') == projects[name].get('model'),
                    'Preparation model differs from the selected component')
            projects[name]['prepared'] = prepared(repository, receipt, projects[name], Path(directory) / name, candidate_sources, plan['channel'])
        if plan['platform']:
            repository = f'carmanspb/{PLATFORM}'
            platform = prepared(repository, receipts[repository], {'repository': repository}, Path(directory) / PLATFORM, candidate_sources, plan['channel'])
        if manifest is None:
            return bootstrap_selection(plan, projects, platform, tags, next_tag=next_feed_tag)
        result = select(plan, manifest, baseline['platform'], projects, platform,
                        baseline['prior_firmware'], checkout, baseline['previous_feed'], tags,
                        version_to_apk=apk_version, next_tag=next_feed_tag)
        require(result.get('no_op') or int(result['platform']['version'].split('.', 1)[0]) >= baseline['active_major'],
                'The newest Platform major must be selected before updating its feed')
        return result


def feed_tags():
    tags = []
    for endpoint, field in [('tags', 'name'), ('releases', 'tag_name')]:
        tags.extend(subprocess.check_output(['gh', 'api', '--paginate', f'repos/carmanspb/{FEED}/{endpoint}?per_page=100',
                    '--jq', f'.[].{field}'], text=True, env={**os.environ, 'GH_TOKEN': os.environ['FEED_TOKEN']}).splitlines())
    return tags


def relay_candidate(selection, source):
    require(selection.get('new_feed') is False and selection['orchestration']['full_firmware'],
            'Only full firmware with an unchanged feed uses the Root relay')
    context = selection['orchestration']
    previous = selection['previous_feed']
    feed = {'release_tag': previous['release_tag'], 'bundle_sha256': previous['sha256'], 'source': source}
    if 'repository_scope' in previous:
        feed['repository_scope'] = previous['repository_scope']
    if 'source' in previous:
        feed['origin_source'] = previous['source']
    return {'schema_version': 1, 'channel': selection['channel'], 'full_firmware': True,
            'platform': selection['platform'], 'components': selection['components'], 'feed': feed,
            'orchestration': {key: context[key] for key in ('request_id', 'workflow_commit')},
            'release_projects': [], 'release_platform': False, 'release_feed': False}


def outputs(values):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
        for key, value in values.items():
            stream.write(key + '=' + (json.dumps(value, separators=(',', ':')) if isinstance(value, (dict, list))
                                      else str(value).lower() if isinstance(value, bool) else str(value)) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['initialize', 'collect', 'report', 'finish-noop', 'relay'])
    parser.add_argument('--options', type=Path)
    parser.add_argument('--projects', type=Path)
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--baseline', type=Path, default=Path('baseline'))
    parser.add_argument('--stable-checkout', type=Path, default=Path('.'))
    parser.add_argument('--receipts', type=Path)
    parser.add_argument('--selection', type=Path, default=Path('selection/selection.json'))
    args = parser.parse_args()
    if args.mode == 'initialize':
        projects = tomllib.loads(args.projects.read_text())['projects']
        initialize(json.loads(args.options.read_text()), projects, args.checkout, args.baseline, args.stable_checkout)
    elif args.mode == 'report':
        from release_candidate_identity import request_active, request_reference
        baseline = json.loads((args.baseline / 'baseline.json').read_text())
        plan = baseline['plan']
        require(plan['options'] == normalize_options(json.loads(args.options.read_text()))
                and plan['request_id'] == int(os.environ['GITHUB_RUN_ID'])
                and plan['workflow_commit'] == os.environ['GITHUB_SHA'], 'Restored request differs from its original selection')
        outputs({'plan': plan, 'active': request_active({'orchestration': plan},
                 lambda run_id: request_reference(REPOSITORY, run_id))})
    elif args.mode == 'collect':
        projects = tomllib.loads(args.projects.read_text())['projects']
        value = collect(json.loads((args.baseline / 'baseline.json').read_text()), json.loads(args.receipts.read_text()),
                        projects, args.checkout, feed_tags())
        args.selection.parent.mkdir(parents=True, exist_ok=True)
        args.selection.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')
    elif args.mode == 'finish-noop':
        finish_noop(json.loads((args.baseline / 'baseline.json').read_text())['plan'])
    else:
        selection = json.loads(args.selection.read_text())
        source = {'repository': REPOSITORY, 'branch': 'main', 'source_commit': os.environ['GITHUB_SHA'],
                  'workflow_commit': os.environ['GITHUB_SHA'], 'run_id': int(os.environ['GITHUB_RUN_ID']),
                  'workflow': '.github/workflows/prepare-selected-release.yml',
                  'artifact_id': int(os.environ['RELAY_ARTIFACT_ID']),
                  'sha256': os.environ['RELAY_ARTIFACT_DIGEST'].removeprefix('sha256:')}
        Path('candidate.json').write_text(json.dumps(relay_candidate(selection, source), indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
