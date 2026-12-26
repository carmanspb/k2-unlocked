"""Restricted emulator-only QMP interventions requested by the guest exercise."""
import json
import socket
from pathlib import Path

import profiles


def qmp_control(path, value):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(10)
        client.connect(path)
        stream = client.makefile('rb')
        if 'QMP' not in json.loads(stream.readline()):
            raise RuntimeError('Missing QMP greeting')
        for request in ({'execute': 'qmp_capabilities'},
                        {'execute': 'qom-set', 'arguments': {
                            'path': '/machine', 'property': 'control', 'value': value}}):
            client.sendall(json.dumps(request).encode() + b'\n')
            while True:
                reply = json.loads(stream.readline())
                if 'event' not in reply:
                    if 'return' not in reply:
                        raise RuntimeError(f'QMP intervention failed: {reply}')
                    break


class Actions:
    def __init__(self, row):
        self.expected = (['external-out', 'external-in']
                         if profiles.scenario(row) == 'runout-active-cancel' else [])
        self.seen = []

    def observe(self, output):
        requests = [line.removeprefix('K2 ACTION ') for line in output.splitlines()
                    if line.startswith('K2 ACTION ')]
        if requests[:len(self.seen)] != self.seen or requests != self.expected[:len(requests)]:
            raise RuntimeError(f'Unexpected emulator action sequence: {requests}')
        for action in requests[len(self.seen):]:
            value = {'external-out': 'filament0=out', 'external-in': 'filament0=in'}[action]
            qmp_control('qmp', value)
            self.seen.append(action)
            with Path('actions.log').open('a') as stream:
                print(action, value, 'ack', file=stream)

    def assert_complete(self):
        if self.seen != self.expected:
            raise RuntimeError(f'Missing emulator interventions: {self.expected[len(self.seen):]}')
