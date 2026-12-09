"""Resume an exact downstream dispatch without repeating an ambiguous POST."""

import json
import os
from pathlib import Path
import tempfile

from prepare_ota import require
from workflow_checkpoint import REPOSITORY, restore

WORKFLOW = 'prepare-selected-release.yml'


def checkpoint(request, destination, transport):
    run_id = int(os.environ['GITHUB_RUN_ID'])
    artifacts = transport.github_json(REPOSITORY, f'actions/runs/{run_id}/artifacts?per_page=100')
    require(artifacts['total_count'] <= len(artifacts['artifacts']), 'Dispatch checkpoint response is incomplete')
    receipts = []
    had_intent = False
    for record in artifacts['artifacts']:
        name = record['name']
        if name != 'release-dispatch-intent' and not name.startswith('workflow-dispatch-'):
            continue
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'checkpoint'
            restore(name, root, WORKFLOW, transport)
            if name == 'release-dispatch-intent':
                require(json.loads((root / 'intent.json').read_text()) == request, 'Dispatch intent differs from complete requested inputs')
                had_intent = True
            else:
                receipt = json.loads((root / 'dispatched-workflow.json').read_text())
                require(all(receipt.get(key) == value for key, value in request.items()),
                        'Saved dispatch receipt differs from complete requested inputs')
                require(type(receipt.get('run_id')) is int and receipt['run_id'] > 0, 'Saved dispatch lacks its native run ID')
                receipts.append(receipt)
    require(len({item['run_id'] for item in receipts}) <= 1, 'Multiple accepted dispatches require owner review')
    require(receipts or not had_intent, 'Dispatch response is unknown; inspect the target workflow before retrying')
    destination.mkdir(parents=True)
    (destination / 'intent.json').write_text(json.dumps(request, indent=2, sort_keys=True) + '\n')
    return had_intent, receipts[-1] if receipts else None


if __name__ == '__main__':
    import candidate_sources
    request = {'repository': os.environ['TARGET_REPOSITORY'], 'workflow': os.environ['TARGET_WORKFLOW'],
               'ref': 'main', 'inputs': json.loads(Path('workflow-inputs.json').read_text())}
    require(len(json.dumps(request['inputs']).encode()) <= 65535, 'Selected release exceeds GitHub dispatch input size')
    had_intent, receipt = checkpoint(request, Path('dispatch-intent'), candidate_sources)
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        output.write('saved-intent=' + str(had_intent).lower() + '\n')
        output.write('previous=' + (json.dumps(receipt, separators=(',', ':')) if receipt else '') + '\n')
        output.write('inputs=' + json.dumps(request['inputs'], separators=(',', ':')) + '\n')
