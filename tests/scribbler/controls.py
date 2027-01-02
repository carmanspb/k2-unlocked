"""Restricted emulator-only QMP interventions requested by the guest exercise."""
import json
import re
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
        self.link_reclaim = row.get('multicfs') == 'startup-link-reclaim'
        self.unit_count = profiles.unit_count(row) if self.link_reclaim else 0
        self.seen = []

    def observe(self, output):
        requests = [line.removeprefix('K2 ACTION ') for line in output.splitlines()
                    if line.startswith('K2 ACTION ')]
        if self.link_reclaim:
            if requests[:len(self.seen)] != self.seen or len(requests) > 2:
                raise RuntimeError('Unexpected CFS link intervention sequence')
            parsed = [re.fullmatch(r'cfs-link-(off|on)-([1-4])', action) for action in requests]
            if (any(not match or match[1] != ('off' if i == 0 else 'on')
                    or int(match[2]) > self.unit_count for i, match in enumerate(parsed))
                    or (len(parsed) == 2 and parsed[0][2] != parsed[1][2])):
                raise RuntimeError('Invalid scoped CFS link intervention')
            for action, match in zip(requests[len(self.seen):], parsed[len(self.seen):]):
                # Per-board QMP; the unit machine's *local* property is cfs1.
                # This cuts/restores UART only, never claims a power cycle.
                path, value = 'box-qmp' + match[2], 'cfs1=' + match[1]
                qmp_control(path, value)
                self.seen.append(action)
                with open('actions.log', 'a') as stream:
                    print(action, path, value, 'ack', file=stream)
            return
        if requests[:len(self.seen)] != self.seen or requests != self.expected[:len(requests)]:
            raise RuntimeError(f'Unexpected emulator action sequence: {requests}')
        for action in requests[len(self.seen):]:
            value = {'external-out': 'filament0=out', 'external-in': 'filament0=in'}[action]
            qmp_control('qmp', value)
            self.seen.append(action)
            with Path('actions.log').open('a') as stream:
                print(action, value, 'ack', file=stream)

    def assert_complete(self):
        if self.link_reclaim:
            if len(self.seen) != 2:
                raise RuntimeError('Missing scoped CFS link interventions')
            return
        if self.seen != self.expected:
            raise RuntimeError(f'Missing emulator interventions: {self.expected[len(self.seen):]}')
