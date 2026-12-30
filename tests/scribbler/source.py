"""Select the emulator branch from the exact assembled release identity."""
import json
from pathlib import Path
import re
import sys


def branch(run, identity, nightly):
    if nightly:
        if not re.fullmatch(r'[0-9a-f]{40}', nightly):
            raise ValueError('Expected exact nightly source commit')
        return 'develop'
    if (identity.get('repository') != run['head_repository']['full_name']
            or identity.get('workflow_commit') != run['head_sha']):
        raise ValueError('Release identity differs from the assembly workflow')
    channel = identity.get('channel')
    if channel not in {'alpha', 'beta', 'stable'}:
        raise ValueError('Unknown release channel')
    return 'main' if channel == 'stable' else 'develop'


if __name__ == '__main__':
    run_path, identity_path, nightly = sys.argv[1:]
    run = json.loads(Path(run_path).read_text())
    identity = {} if nightly else json.loads(Path(identity_path).read_text())
    print(branch(run, identity, nightly))
