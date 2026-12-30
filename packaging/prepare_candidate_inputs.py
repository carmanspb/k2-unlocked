"""Prepare firmware assembly inputs from verified CI candidate artifacts."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

import apk_feed
from prepare_release_inputs import PLATFORM, PLATFORM_ASSETS, fetch_asset, release
from prepare_ota import require
from verify_trial_inputs import verify


PREPARE_WORKFLOW = '.github/workflows/prepare-release.yml'


def extract(archive, files, name, destination, checksum):
    require(name in files, f'Candidate lacks {name}')
    target = destination / name
    with archive.open(files[name]) as source, target.open('xb') as output:
        shutil.copyfileobj(source, output)
    require(apk_feed.digest(target) == checksum, f'Candidate payload checksum differs: {name}')
    return target


def platform_inputs(selection, destination, transport, channel):
    version = selection['version']
    require(apk_feed.VERSION.fullmatch(version), 'Invalid candidate Platform version')
    require(channel != 'stable' or '-' not in version, 'Stable firmware requires a stable Platform')
    records = {}
    if 'release_tag' in selection:
        require(selection['release_tag'] == 'v' + version, 'Platform release tag differs from selected version')
        record, revision = release(PLATFORM, selection['release_tag'], allow_prerelease=channel != 'stable')
        fetch_asset(PLATFORM, selection['release_tag'], record, 'distribution-assets.json', destination)
        manifest = json.loads((destination / 'distribution-assets.json').read_text())
        branch = 'main'
        fetch = lambda name, checksum: fetch_asset(PLATFORM, selection['release_tag'], record, name, destination, checksum)
    else:
        source = selection['source']
        branch = source['branch']
        selected_branch = source.get('source_branch', branch)
        allowed = {'main'} if channel == 'stable' else {'develop', *({'main'} if '-' not in version else set())}
        require(selected_branch in allowed and source['workflow'] == PREPARE_WORKFLOW,
                'Platform candidate must use the preparation workflow on the selected channel branch')
        revision = source['source_commit']
        with tempfile.TemporaryDirectory() as work:
            artifact = transport.download_candidate(source, {'repository': PLATFORM}, Path(work) / 'platform.zip')
            with zipfile.ZipFile(artifact) as archive:
                files = transport.members(archive)
                manifest = transport.read_json(archive, files, 'distribution-assets.json')
                validate_platform_manifest(manifest, version, revision)
                for name, checksum in manifest['files'].items():
                    extract(archive, files, name, destination, checksum)
        fetch = None
    validate_platform_manifest(manifest, version, revision)
    for role, name in PLATFORM_ASSETS.items():
        checksum = manifest['files'][name]
        if fetch:
            fetch(name, checksum)
        records[role] = {'repository': PLATFORM, 'branch': branch, 'revision': revision,
                         'filename': name, 'sha256': checksum}
    return records


def validate_platform_manifest(manifest, version, revision):
    require(manifest.get('schema') == 1 and manifest.get('platform_version') == version
            and manifest.get('source_revision') == revision
            and set(manifest.get('files', {})) == set(PLATFORM_ASSETS.values()),
            'Platform distribution manifest differs from selected candidate')
    require(all(isinstance(value, str) and apk_feed.HASH.fullmatch(value)
                for value in manifest['files'].values()), 'Invalid Platform asset checksum')


def candidate_version(candidate, *, required=True):
    require(candidate.get('schema_version') == 1, 'Unsupported release candidate schema')
    channel = candidate['channel']
    require(channel in {'alpha', 'beta', 'stable'}, 'Invalid release channel')
    if 'version' not in candidate and not required:
        require(type(candidate.get('full_firmware')) is bool, 'Select whether to assemble full firmware')
        return None
    version = candidate['version']
    suffix = '' if channel == 'stable' else rf'-{channel}\.[1-9][0-9]*'
    require(isinstance(version, str) and re.fullmatch(rf'[0-9]+\.[0-9]+\.[0-9]+{suffix}', version),
            'Distribution version differs from release channel')
    require(type(candidate.get('full_firmware')) is bool, 'Select whether to assemble full firmware')
    return version


def staged_inputs(candidate, destination, output, transport):
    source = candidate['prepared_inputs']
    require(source['repository'] == 'carmanspb/k2-unlocked'
            and source['workflow'] == '.github/workflows/propose-release-candidate.yml',
            'Use the trusted main proposal input artifact')
    require(not destination.exists() and not output.exists(), 'Use fresh assembly input paths')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        root = Path(work)
        archive_path = transport.download_candidate(source, {'repository': 'carmanspb/k2-unlocked'},
            root / 'prepared.zip', control_policy=transport.ROOT_PREPARED_INPUTS, wait_timeout=180)
        with zipfile.ZipFile(archive_path) as archive:
            files = transport.members(archive)
            request = transport.read_json(archive, files, 'candidate-request.json')
            expected = {key: value for key, value in candidate.items() if key != 'prepared_inputs'}
            require(request == expected, 'Staged inputs differ from the reviewed candidate selection')
            manifest = transport.read_json(archive, files, 'assembly-inputs.json')
            require(manifest.get('schema') == 2 and set(manifest.get('artifacts', {})) ==
                    {'platform', 'kernel', 'platform-tools', 'apk-feed'}, 'Expected complete staged APK assembly inputs')
            staging = root / 'artifacts'
            staging.mkdir()
            for item in manifest['artifacts'].values():
                name = item['filename']
                require(isinstance(name, str) and Path(name).name == name and name not in {'', '.', '..'},
                        'Use simple staged input filenames')
                extract(archive, files, name, staging, item['sha256'])
        verify(manifest, staging)
        staging.rename(destination)
    with output.open('x') as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write('\n')
    return manifest


@contextmanager
def platform_release_access():
    previous = os.environ.get('GH_TOKEN')
    if os.environ.get('PLATFORM_TOKEN'):
        os.environ['GH_TOKEN'] = os.environ['PLATFORM_TOKEN']
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop('GH_TOKEN', None)
        else:
            os.environ['GH_TOKEN'] = previous


def reusable_platform_inputs(candidate, destination, transport, channel, registry):
    selected = candidate['platform']
    try:
        return platform_inputs(selected, destination, transport, channel)
    except ValueError as error:
        if not isinstance(error, getattr(transport, 'CandidateUnavailable', ())):
            raise
    from materialize_platform_baseline import materialize_platform, load_staged_platform
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        approved = apk_feed.unpack(destination / 'apk-feed.tar.gz', work / 'verified-feed',
                                   selected['version'], candidate['feed']['bundle_sha256'])
        apk_feed.verify_signatures(work / 'verified-feed', approved, registry['signing_key_sha256'])
        with platform_release_access():
            materialize_platform(selected, approved, work / 'durable')
        manifest = load_staged_platform(selected, work / 'durable', work / 'verified-platform',
                                        approved_signed_manifest=approved)
        validate_platform_manifest(manifest, selected['version'], selected['source']['source_commit'])
        for name in PLATFORM_ASSETS.values():
            shutil.copyfile(work / 'verified-platform' / name, destination / name)
    return {role: {'repository': PLATFORM, 'branch': selected['source']['branch'],
                   'revision': selected['source']['source_commit'], 'filename': name,
                   'sha256': manifest['files'][name]} for role, name in PLATFORM_ASSETS.items()}


def prepare(candidate, destination, output, transport, *, registry=None):
    candidate_version(candidate, required=False)
    if 'prepared_inputs' in candidate:
        return staged_inputs(candidate, destination, output, transport)
    channel = candidate['channel']
    require(not output.exists(), 'Candidate input manifest already exists')
    registry = registry if registry is not None else apk_feed.load_registry()
    platform_version = candidate['platform']['version']
    major = platform_version.split('.', 1)[0]
    entry = apk_feed.channel_entries(registry, channel).get(major)
    require(entry is not None and entry['release_tag'] == candidate['feed']['release_tag']
            and entry['sha256'] == candidate['feed']['bundle_sha256'],
            'Candidate feed must be selected in the reviewed APK registry')
    require(not destination.exists(), 'Use a fresh candidate input directory')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        staging = Path(work) / 'inputs'
        staging.mkdir()
        source = candidate['feed']['source']
        expected_workflow = '.github/workflows/prepare-selected-release.yml' if source.get('repository') == 'carmanspb/k2-unlocked' else PREPARE_WORKFLOW
        require(source['workflow'] == expected_workflow, 'Use the verified feed preparation workflow')
        arguments = {}
        repository = apk_feed.FEED_REPOSITORY
        if source.get('repository') == 'carmanspb/k2-unlocked':
            context = candidate.get('orchestration', {})
            require(source['run_id'] == context.get('request_id')
                    and source['source_commit'] == source.get('workflow_commit') == context.get('workflow_commit'),
                    'Root feed relay differs from this coordinated release request')
            repository = 'carmanspb/k2-unlocked'
            arguments = {'control_policy': transport.ROOT_SIGNED_FEED_RELAY, 'wait_timeout': 180}
        archive_path = transport.download_candidate(source, {'repository': repository},
                                                    Path(work) / 'feed.zip', **arguments)
        with zipfile.ZipFile(archive_path) as archive:
            files = transport.members(archive)
            extract(archive, files, 'apk-feed.tar.gz', staging, entry['sha256'])
        artifacts = reusable_platform_inputs(candidate, staging, transport, channel, registry)
        artifacts['apk-feed'] = {'repository': repository, 'branch': source['branch'],
                                 'revision': source['source_commit'], 'filename': 'apk-feed.tar.gz',
                                 'sha256': entry['sha256']}
        manifest = {'schema': 2, 'artifacts': artifacts}
        verify(manifest, staging)
        staging.rename(destination)
    with output.open('x') as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write('\n')
    return manifest


if __name__ == '__main__':
    import candidate_sources

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prepare(json.loads(args.candidate.read_text()), args.artifacts, args.output, candidate_sources)
