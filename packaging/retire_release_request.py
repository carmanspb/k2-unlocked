"""Retire one stopped release request after verifying its saved run handles."""

import json
import os
from pathlib import Path
import re
import tempfile

from prepare_ota import require
from release_request_lock import delete_owned_ref
from workflow_checkpoint import REPOSITORY, restore

WORKFLOW = 'prepare-selected-release.yml'
FEED = 'carmanspb/k2-unlocked-package-feed'


def retire(run_id, transport, token):
    require(re.fullmatch(r'[1-9][0-9]*', run_id), 'Enter the numeric release request run ID')
    run = transport.github_json(REPOSITORY, f'actions/runs/{run_id}')
    require(str(run['id']) == run_id and run['status'] == 'completed'
            and run['event'] == 'workflow_dispatch' and run['head_branch'] == 'main'
            and run['head_repository']['full_name'] == REPOSITORY
            and run['path'] == '.github/workflows/' + WORKFLOW,
            'Select a completed K2 Unlocked release preparation run on main')
    commit = run['head_sha']
    environment = {'GITHUB_RUN_ID': run_id, 'GITHUB_SHA': commit}
    artifacts = transport.github_json(REPOSITORY, f'actions/runs/{run_id}/artifacts?per_page=100')
    records = artifacts['artifacts']
    require(artifacts['total_count'] <= len(records), 'Release checkpoints are incomplete')
    names = {record['name'] for record in records}

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        preparation = sorted(name for name in names if re.fullmatch(r'component-preparation-checkpoint-[1-9][0-9]*', name))
        for name in preparation:
            folder = root / name
            restore(name, folder, WORKFLOW, transport, environment=environment)
            for intent in folder.glob('*.intent.json'):
                receipt = intent.with_suffix('').with_suffix('.receipt.json')
                require(receipt.is_file(), f'Inspect the dispatch without a receipt in {name}: {intent.name}')
            for receipt in folder.glob('*.receipt.json'):
                check_stopped(json.loads(receipt.read_text()), transport)

        handoffs = [name for name in names if name.startswith('workflow-dispatch-')]
        if handoffs:
            receipts = []
            for index, name in enumerate(handoffs):
                folder = root / f'handoff-{index}'
                restore(name, folder, WORKFLOW, transport, environment=environment)
                receipts.append(json.loads((folder / 'dispatched-workflow.json').read_text()))
            receipt = receipts[0]
            require(all(item == receipt for item in receipts),
                    'Different downstream dispatches require manual review')
            require(receipt['repository'] == FEED and receipt['workflow'] == 'prepare-release.yml',
                    'Inspect the firmware integration request before clearing its lock')
            downstream = check_stopped(receipt, transport)
            require(downstream['conclusion'] in {'failure', 'cancelled', 'timed_out', 'startup_failure'},
                    'Inspect the prepared feed and firmware integration before clearing this lock')
        else:
            require('release-dispatch-intent' not in names and run['conclusion'] != 'success',
                    'Inspect the downstream dispatch before clearing this lock')
            if not preparation:
                jobs = transport.github_json(REPOSITORY, f'actions/runs/{run_id}/jobs?per_page=100')
                starts = [job for job in jobs['jobs'] if job['name'] == 'Prepare selected source repositories']
                require(jobs['total_count'] <= len(jobs['jobs']) and len(starts) == 1
                        and starts[0]['conclusion'] == 'skipped',
                        'Inspect component preparations before clearing a request with no checkpoint')

    delete_owned_ref(REPOSITORY, f'heads/repo/release-request-{run_id}', commit, token)


def check_stopped(receipt, transport):
    repo = receipt['repository']
    run_id = receipt['run_id']
    run = transport.github_json(repo, f'actions/runs/{run_id}')
    require(run['id'] == run_id and run['head_repository']['full_name'] == repo
            and run['path'] == '.github/workflows/' + receipt['workflow']
            and run['head_branch'] == receipt['ref'] and run['event'] == 'workflow_dispatch'
            and run['head_sha'] == receipt.get('workflow_commit', run['head_sha'])
            and run['status'] == 'completed',
            f'Wait for or cancel the recorded workflow before retiring: https://github.com/{repo}/actions/runs/{run_id}')
    return run


if __name__ == '__main__':
    import candidate_sources

    request = os.environ['REQUEST_ID']
    retire(request, candidate_sources, os.environ['ROOT_TOKEN'])
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
        summary.write(f'Retired release request {request}. Start **01 Prepare selected release** to select fresh inputs.\n')
