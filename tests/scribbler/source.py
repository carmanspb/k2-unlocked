"""Validate the release identity; firmware integration uses Scribbler main."""
import ast
import json
from pathlib import Path
import re
import sys


def branch(run, identity, nightly):
    if nightly:
        if not re.fullmatch(r'[0-9a-f]{40}', nightly):
            raise ValueError('Expected exact nightly source commit')
        return 'main'
    if (identity.get('repository') != run['head_repository']['full_name']
            or identity.get('workflow_commit') != run['head_sha']):
        raise ValueError('Release identity differs from the assembly workflow')
    channel = identity.get('channel')
    if channel not in {'alpha', 'beta', 'stable'}:
        raise ValueError('Unknown release channel')
    return 'main'


def verify_abi(packaged, nightly):
    """Do not overlay a different native client ABI onto a signed guest."""
    def abi(root):
        path = root / 'extras/k2_hardware_bus_client.py'
        if not path.is_file():
            return None
        for node in ast.parse(path.read_text()).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id == 'IPC_VERSION'):
                value = ast.literal_eval(node.value)
                if type(value) is int and value > 0:
                    return value
        raise ValueError('Cannot establish Hardware Bus client ABI')

    if abi(packaged) != abi(nightly):
        raise ValueError('Nightly client ABI differs from the assembled Hardware Bus client ABI')


if __name__ == '__main__':
    if sys.argv[1] == 'abi':
        verify_abi(Path(sys.argv[2]), Path(sys.argv[3]))
        sys.exit(0)
    run_path, identity_path, nightly = sys.argv[1:]
    run = json.loads(Path(run_path).read_text())
    identity = {} if nightly else json.loads(Path(identity_path).read_text())
    print(branch(run, identity, nightly))
