"""Report exact coordinated candidate readiness without rebuilding firmware."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
import zipfile

import finalization_state as state
from release_candidate_identity import identity

WORKFLOW = '.github/workflows/assemble-candidate.yml'
CONTEXT = 'release/candidate-ready'
ACTIVE = {'queued', 'in_progress', 'waiting', 'requested', 'pending'}


def candidate(source):
    record = state.api('contents/config/release-candidate.json?ref=' + source, missing=True)
    if record is None:
        return None, None
    if record.get('type') != 'file' or record.get('size', 0) > 4 * 1024 * 1024:
        raise ValueError('Candidate readiness requires a bounded committed selection')
    raw = base64.b64decode(record['content'])
    return json.loads(raw), raw


def same_inputs(before, after):
    if before == after:
        return True
    compared = state.api(f'compare/{before}...{after}')
    if compared['status'] not in {'ahead', 'identical'} or len(compared['files']) >= 300:
        return False
    for entry in compared['files']:
        for name in (entry['filename'], entry.get('previous_filename', entry['filename'])):
            path = PurePosixPath(name)
            if path.parts[0] not in {'docs', '.agents'} and not (len(path.parts) == 1 and path.suffix.lower() == '.md'):
                return False
    return True


def trusted(run):
    return (run['head_repository']['full_name'] == state.REPOSITORY and run['head_branch'] == 'develop'
            and run['path'] == WORKFLOW and run['event'] in {'push', 'workflow_dispatch'})


def assembly_artifacts(run):
    if 'run_attempt' in run:
        from candidate_artifacts import select_artifact
        request = lambda repository, endpoint: state.api(endpoint)
        firmware = select_artifact(state.REPOSITORY, run, 'firmware-candidate',
            'Validate the selected feed and assemble requested firmware', request=request)
        small = select_artifact(state.REPOSITORY, run, 'candidate-release-identity',
            'Select the version of the integrated firmware', request=request)
        return firmware, small
    records = state.api(f"actions/runs/{run['id']}/artifacts?per_page=100")['artifacts']
    firmware = [record for record in records if record['name'] == 'firmware-candidate' and not record['expired']]
    small = [record for record in records if record['name'] == 'candidate-release-identity' and not record['expired']]
    if len(firmware) != 1 or len(small) != 1:
        return None, None
    return firmware[0], small[0]


def verified_identity(run, selected, raw):
    _, artifact = assembly_artifacts(run)
    if artifact is None:
        return False
    if artifact['workflow_run']['id'] != run['id'] or artifact['workflow_run']['head_sha'] != run['head_sha']:
        raise ValueError('Readiness identity artifact belongs to another assembly')
    data = subprocess.check_output(['gh', 'api', f"repos/{state.REPOSITORY}/actions/artifacts/{artifact['id']}/zip"])
    if hashlib.sha256(data).hexdigest() != (artifact.get('digest') or '').removeprefix('sha256:'):
        raise ValueError('Readiness identity artifact checksum differs')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if names.count('release-identity.json') != 1 or archive.getinfo('release-identity.json').file_size > 4 * 1024 * 1024:
            raise ValueError('Readiness requires one bounded release identity')
        value = json.loads(archive.read('release-identity.json'))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'candidate.json'
        path.write_bytes(raw)
        expected = identity(path, run['head_sha'], value.get('version') or '')
    if value != expected:
        raise ValueError('Readiness identity differs from the exact candidate bytes and assembly source')
    return True


def find(source, selected, raw):
    rows = state.api('actions/workflows/assemble-candidate.yml/runs?branch=develop&per_page=100')['workflow_runs']
    pending = False
    checksum = hashlib.sha256(raw).hexdigest()
    for listed in sorted(rows, key=lambda run: run['id'], reverse=True):
        if not trusted(listed) or not same_inputs(listed['head_sha'], source):
            continue
        candidate_data, candidate_raw = candidate(listed['head_sha'])
        if candidate_raw is None or hashlib.sha256(candidate_raw).hexdigest() != checksum:
            continue
        if listed['status'] in ACTIVE:
            pending = True
            continue
        if listed['status'] == 'completed' and listed['conclusion'] == 'success':
            run = state.api(f"actions/runs/{listed['id']}")
            if trusted(run) and run['status'] == 'completed' and run['conclusion'] == 'success' and verified_identity(run, selected, raw):
                return {'ready': True, 'pending': False, 'run_id': run['id'],
                        **({'run_attempt': run['run_attempt']} if 'run_attempt' in run else {})}
    return {'ready': False, 'pending': pending, 'run_id': None}


def evaluate(source):
    selected, raw = candidate(source)
    if selected is None or 'orchestration' not in selected or state.lease(selected) is None:
        return {'ready': True, 'pending': False, 'run_id': None}
    if selected.get('channel') != 'stable':
        return {'ready': False, 'pending': False, 'run_id': None}
    return find(source, selected, raw)


def report(source, result):
    status = 'success' if result['ready'] else 'pending' if result['pending'] else 'failure'
    description = ('Exact selected assembly verified' if result['ready'] else
                   'Selected assembly is still running' if result['pending'] else 'Selected assembly needs validation')
    state.api('statuses/' + source, method='POST', control=True,
              body={'state': status, 'context': CONTEXT, 'description': description,
                    'target_url': f"https://github.com/{state.REPOSITORY}/actions/runs/{os.environ['GITHUB_RUN_ID']}"})


def main():
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    pull = event['pull_request']
    if pull['head']['ref'] != 'develop' or (pull['head'].get('repo') or {}).get('full_name') != state.REPOSITORY:
        raise ValueError('Promote this repository develop source into main')
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.release-tools/scripts'))
    report(pull['head']['sha'], evaluate(pull['head']['sha']))


if __name__ == '__main__':
    main()
