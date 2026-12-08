"""Restore immutable checkpoints belonging to this exact trusted control run."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import apk_feed
from prepare_ota import require

REPOSITORY = 'carmanspb/k2-unlocked'


def restore(name, destination, workflow, transport, *, environment=os.environ):
    run_id = int(environment['GITHUB_RUN_ID'])
    commit = environment['GITHUB_SHA']
    run = transport.github_json(REPOSITORY, f'actions/runs/{run_id}')
    require(run['id'] == run_id and run['head_sha'] == commit and run['head_branch'] == 'main'
            and run['event'] == 'workflow_dispatch' and run['path'] == '.github/workflows/' + workflow
            and run['head_repository']['full_name'] == REPOSITORY,
            'Checkpoint must belong to this exact trusted main control run')
    records = transport.github_json(REPOSITORY, f'actions/runs/{run_id}/artifacts?per_page=100')
    require(records['total_count'] <= len(records['artifacts']), 'Checkpoint artifact response is incomplete')
    matches = [item for item in records['artifacts'] if item['name'] == name]
    require(len(matches) <= 1, 'Checkpoint artifact name is ambiguous')
    if not matches:
        return None
    record = matches[0]
    require(not record['expired'] and record['workflow_run']['id'] == run_id
            and record['workflow_run']['head_sha'] == commit, 'Checkpoint expired or belongs to another source')
    require(not destination.exists(), 'Use a fresh checkpoint directory')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        archive = Path(directory) / 'checkpoint.zip'
        with archive.open('xb') as output:
            subprocess.run(['gh', 'api', f'repos/{REPOSITORY}/actions/artifacts/{record["id"]}/zip'],
                           stdout=output, check=True)
        require(record['digest'] == 'sha256:' + apk_feed.digest(archive), 'Checkpoint archive checksum differs')
        staged = Path(directory) / 'files'
        staged.mkdir()
        with zipfile.ZipFile(archive) as stream:
            for filename, item in transport.members(stream).items():
                target = staged / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                with stream.open(item) as incoming, target.open('xb') as output:
                    shutil.copyfileobj(incoming, output)
        staged.rename(destination)
    return record


if __name__ == '__main__':
    import candidate_sources
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--workflow', required=True)
    args = parser.parse_args()
    record = restore(args.name, args.destination, args.workflow, candidate_sources)
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        output.write('restored=' + str(record is not None).lower() + '\n')
        output.write('artifact-id=' + (str(record['id']) if record else '') + '\n')
        output.write('artifact-digest=' + (record['digest'] if record else '') + '\n')
