"""Bind a distribution version to the exact integrated candidate and source."""

import hashlib
import json
from pathlib import Path
import re
import subprocess

from prepare_candidate_inputs import candidate_version
from prepare_ota import require


def identity(candidate_path, source, version, workflow=None, updater_source=None, *, verification_only=False):
    candidate_path = Path(candidate_path)
    candidate = json.loads(candidate_path.read_text())
    expected = candidate_version(candidate, required=False)
    require(re.fullmatch(r'[0-9a-f]{40}', source), 'Use the exact assembly source commit')
    if candidate['full_firmware']:
        # Validate the calculated version with the same channel rules as legacy assertions.
        candidate_version({**candidate, 'version': version})
        require(expected is None or expected == version, 'Calculated version differs from the expected version')
    else:
        require(not version, 'Component-only integration does not allocate a distribution release')
    require(workflow is None or re.fullmatch(r'[0-9a-f]{40}', workflow), 'Use the exact main workflow commit')
    require(type(verification_only) is bool and (not verification_only or workflow is not None),
            'Validation-only evidence requires the trusted main workflow')
    record = {'schema_version': 1, 'repository': 'carmanspb/k2-unlocked',
            'channel': candidate['channel'], 'version': version or None,
            'source_commit': source, 'workflow_commit': workflow or source,
            'tag': 'v' + version if version else None, 'candidate_sha256': hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
            'request_id': candidate.get('orchestration', {}).get('request_id')}
    if workflow is not None:
        record.update(source_branch='develop', workflow_ref='main')
        if candidate['full_firmware']:
            require(isinstance(updater_source, str) and re.fullmatch(r'[0-9a-f]{40}', updater_source),
                    'Record the exact reviewed Platform updater source')
            selected = candidate.get('platform', {}).get('source')
            require(selected is None or selected['source_commit'] == updater_source,
                    'Prepared Platform updater must match its selected source')
            record['updater_source'] = updater_source
        else:
            require(updater_source is None, 'Component-only selection has no RAM updater')
    if verification_only:
        record['verification_only'] = True
    return record


def request_active(candidate, lookup):
    if 'orchestration' not in candidate:
        return True
    request = candidate['orchestration']
    require(isinstance(request, dict) and type(request.get('request_id')) is int and request['request_id'] > 0,
            'Expected the coordinator request run ID')
    commit = request.get('workflow_commit')
    require(isinstance(commit, str) and re.fullmatch(r'[0-9a-f]{40}', commit),
            'Expected the exact coordinator workflow commit')
    current = lookup(request['request_id'])
    if current is None:
        return False
    require(current == commit, 'Active request reference differs from the coordinator source')
    return True


def request_reference(repository, run_id):
    result = subprocess.run(['gh', 'api', f'repos/{repository}/git/ref/heads/repo/release-request-{run_id}',
                             '--jq', '.object.sha'], capture_output=True, text=True, check=False)
    if result.returncode and 'HTTP 404' in result.stderr:
        return None
    result.check_returncode()
    return result.stdout.strip()
