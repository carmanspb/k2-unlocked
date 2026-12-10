"""Persist release finalization handles without creating source commits."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import zipfile

from release_request_lock import delete_completed_refs, delete_owned_ref

REPOSITORY = 'carmanspb/k2-unlocked'
WORKFLOW = '.github/workflows/finalize-release.yml'
CHECKPOINT = re.compile(r'refs/heads/repo/release-finalization-([1-9][0-9]*)/a-([1-9][0-9]*)-([1-9][0-9]*)/p-([0-9a-f]{40}|none)/n-([1-9][0-9]*)-([1-9][0-9]*)')


def api(endpoint, *, method='GET', body=None, control=False, missing=False, token=None):
    env = dict(os.environ)
    if control:
        env['GH_TOKEN'] = os.environ['CONTROL_TOKEN']
    if token:
        env['GH_TOKEN'] = token
    command = ['gh', 'api', '--method', method, f'repos/{REPOSITORY}/{endpoint}']
    if body is not None:
        command += ['--input', '-']
    result = subprocess.run(command, env=env, input=json.dumps(body) if body is not None else None,
                            capture_output=True, text=True)
    if missing and result.returncode and re.search(r'\(HTTP 404\)', result.stderr):
        return None
    result.check_returncode()
    return json.loads(result.stdout) if result.stdout.strip() else None


def request(candidate):
    value = candidate.get('orchestration')
    if not isinstance(value, dict) or type(value.get('request_id')) is not int or value['request_id'] < 1:
        raise ValueError('Finalization requires an exact coordinated request run ID')
    if not isinstance(value.get('workflow_commit'), str) or not re.fullmatch('[0-9a-f]{40}', value['workflow_commit']):
        raise ValueError('Finalization requires the exact coordinator workflow source')
    return value


def lease(candidate):
    owner = request(candidate)
    name = f"heads/repo/release-request-{owner['request_id']}"
    record = api('git/ref/' + name, missing=True)
    if record is None:
        return None
    if record['object']['type'] != 'commit' or record['object']['sha'] != owner['workflow_commit']:
        raise ValueError('Release request lease belongs to a different coordinator source')
    return name


def checkpoint_active(checkpoint):
    request_id = checkpoint['request_id']
    if type(request_id) is not int or request_id < 1:
        raise ValueError('Expected the saved coordinated request run ID')
    record = api(f'git/ref/heads/repo/release-request-{request_id}', missing=True)
    if record is None:
        return False
    if record['object']['type'] != 'commit' or not re.fullmatch('[0-9a-f]{40}', record['object']['sha']):
        raise ValueError('Active request lease must identify an exact coordinator commit')
    return True


def find(request_id):
    prefix = f'heads/repo/release-finalization-{request_id}/'
    records = api('git/matching-refs/' + prefix)
    matches = [(record, CHECKPOINT.fullmatch(record['ref'])) for record in records]
    if any(match is None for _, match in matches) or len(matches) > 1:
        raise ValueError('Ambiguous or malformed persisted finalization checkpoint')
    if not matches:
        return None
    record, match = matches[0]
    if record['object']['type'] != 'commit' or not re.fullmatch('[0-9a-f]{40}', record['object']['sha']):
        raise ValueError('Finalization checkpoint must identify an exact assembly commit')
    request, run, artifact, promotion, plan_run, plan_artifact = match.groups()
    return {'ref': record['ref'], 'request_id': int(request), 'assembly_run_id': int(run),
            'assembly_artifact_id': int(artifact), 'promotion_sha': None if promotion == 'none' else promotion,
            'plan_run_id': int(plan_run), 'plan_artifact_id': int(plan_artifact),
            'assembly_source': record['object']['sha']}


def checkpoint_name(plan, plan_run, plan_artifact):
    identity = request(plan['selection'])
    return (f"refs/heads/repo/release-finalization-{identity['request_id']}/"
            f"a-{plan['assembly']['run_id']}-{plan['assembly']['artifact_id']}/"
            f"p-{plan.get('promotion_sha') or 'none'}/n-{int(plan_run)}-{int(plan_artifact)}")


def save(plan, plan_run, plan_artifact):
    if lease(plan['selection']) is None:
        raise ValueError('Release request is no longer active')
    for _ in range(12):
        artifact = api(f'actions/artifacts/{int(plan_artifact)}', control=True, missing=True)
        if artifact is not None:
            break
        time.sleep(5)
    else:
        raise ValueError('Uploaded finalization plan did not become visible')
    if artifact['name'] != 'release-finalization-plan' or artifact['workflow_run']['id'] != int(plan_run):
        raise ValueError('Checkpoint plan artifact belongs to another workflow run')
    name = checkpoint_name(plan, plan_run, plan_artifact)
    previous = find(request(plan['selection'])['request_id'])
    if previous is not None:
        if previous['ref'] != name or previous['assembly_source'] != plan['assembly']['source_commit']:
            raise ValueError('Another finalization checkpoint already owns this release request')
        return name
    api('git/refs', method='POST', control=True,
        body={'ref': name, 'sha': plan['assembly']['source_commit']})
    return name


def load(checkpoint, destination, transport):
    artifact = api(f"actions/artifacts/{checkpoint['plan_artifact_id']}")
    run = api(f"actions/runs/{checkpoint['plan_run_id']}")
    if (artifact['name'] != 'release-finalization-plan' or artifact.get('expired')
            or artifact['workflow_run']['id'] != checkpoint['plan_run_id']
            or artifact['workflow_run']['head_sha'] != run['head_sha']
            or run['head_repository']['full_name'] != REPOSITORY or run['head_branch'] != 'main'
            or run['path'] != WORKFLOW or run['event'] not in {'workflow_run', 'push', 'workflow_dispatch'}):
        raise ValueError('Persisted plan does not belong to a trusted finalization control run')
    main = transport.github_json(REPOSITORY, 'branches/main')['commit']['sha']
    if not transport.source_contains(REPOSITORY, run['head_sha'], main):
        raise ValueError('Persisted plan control source no longer belongs to protected main')
    target = destination / 'saved-plan.zip'
    with target.open('xb') as output:
        subprocess.run(['gh', 'api', f"repos/{REPOSITORY}/actions/artifacts/{artifact['id']}/zip"],
                       stdout=output, check=True)
    expected = (artifact.get('digest') or '').removeprefix('sha256:')
    if transport.digest(target) != expected:
        raise ValueError('Persisted finalization plan transport checksum differs')
    with zipfile.ZipFile(target) as archive:
        files = transport.members(archive)
        if set(files) != {'plan.json', 'combined-notes.md'}:
            raise ValueError('Persisted finalization plan has unexpected assets')
        if files['combined-notes.md'].file_size > 4 * 1024 * 1024:
            raise ValueError('Persisted combined notes are oversized')
        plan = transport.read_json(archive, files, 'plan.json')
        notes = archive.read(files['combined-notes.md'])
    verify_plan(plan, notes, checkpoint)
    return plan, notes


def verify_plan(plan, notes, checkpoint):
    if plan.get('schema_version') != 1 or hashlib.sha256(notes).hexdigest() != plan['notes_sha256']:
        raise ValueError('Persisted combined notes differ from the checkpoint plan')
    selected = request(plan['selection'])
    expected = {'request_id': selected['request_id'], 'assembly_run_id': plan['assembly']['run_id'],
                'assembly_artifact_id': plan['assembly']['artifact_id'],
                'assembly_source': plan['assembly']['source_commit'], 'promotion_sha': plan.get('promotion_sha')}
    if any(checkpoint[key] != value for key, value in expected.items()):
        raise ValueError('Persisted plan differs from its immutable assembly checkpoint')


def delete_owned_lease(name, expected, *, remote=None):
    delete_owned_ref(REPOSITORY, name, expected, os.environ['CONTROL_TOKEN'], remote=remote)


def complete(plan):
    owner = request(plan['selection'])
    name = lease(plan['selection'])
    if name is None:
        raise ValueError('Release request lease disappeared before finalization completed')
    checkpoint = find(owner['request_id'])
    if (checkpoint is None or checkpoint['assembly_source'] != plan['assembly']['source_commit']
            or checkpoint['assembly_run_id'] != plan['assembly']['run_id']
            or checkpoint['assembly_artifact_id'] != plan['assembly']['artifact_id']
            or checkpoint['promotion_sha'] != plan.get('promotion_sha')):
        raise ValueError('Finalization checkpoint differs from the completed release')
    references = {name: owner['workflow_commit'], checkpoint['ref']: checkpoint['assembly_source']}
    # Older finalizers may have created a completion marker before removing the lease.
    done = f"heads/repo/release-finalized-{owner['request_id']}"
    prior = api('git/ref/' + done, missing=True)
    if prior is not None:
        if prior['object']['type'] != 'commit' or prior['object']['sha'] != checkpoint['assembly_source']:
            raise ValueError('Completion marker identifies another assembly source')
        references[done] = checkpoint['assembly_source']
    delete_completed_refs(REPOSITORY, references, os.environ['CONTROL_TOKEN'])
