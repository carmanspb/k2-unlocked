"""Restricted emulator-only QMP interventions requested by the guest exercise."""
import hashlib
import json
import re
import socket
from pathlib import Path

import profiles
import refill_case


def qmp_command(path, request):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(10)
        client.connect(path)
        stream = client.makefile('rb')
        if 'QMP' not in json.loads(stream.readline()):
            raise RuntimeError('Missing QMP greeting')
        for message in ({'execute': 'qmp_capabilities'}, request):
            client.sendall(json.dumps(message).encode() + b'\n')
            while True:
                reply = json.loads(stream.readline())
                if 'event' not in reply:
                    if 'return' not in reply:
                        raise RuntimeError(f'QMP intervention failed: {reply}')
                    break
        return reply['return']


def qmp_control(path, value):
    return qmp_command(path, {'execute': 'qom-set', 'arguments': {
        'path': '/machine', 'property': 'control', 'value': value}})


def qmp_status(path):
    return json.loads(qmp_command(path, {'execute': 'qom-get', 'arguments': {
        'path': '/machine', 'property': 'status'}}))


class RefillActions:
    """Allow only the scoped physical depletion/refill and an observation."""

    def __init__(self):
        self.seen = []

    def observe(self, requests):
        expected = refill_case.ACTIONS
        if requests != expected[:len(requests)] or requests[:len(self.seen)] != self.seen:
            raise RuntimeError('Unexpected source-refill action sequence')
        if len(requests) == len(self.seen):
            return
        name = requests[len(self.seen)]
        state = refill_case.status(qmp_status('box-qmp1'))
        if name == expected[0]:
            if not refill_case.occupied(state) or not state['spool'] or state['old_tail'] != -1:
                raise RuntimeError('Source depletion did not begin with genuine loaded filament')
            command = 'cfs1a=empty'
        elif name == expected[1]:
            if not refill_case.occupied(state):
                raise RuntimeError('Old filament left the head before physical refill')
            if not refill_case.old_clear_inlet(state):
                # Let actual feed/print movement clear the insertion path;
                # no forced position or clock advance.
                return
            command = 'cfs1a=in'
        else:
            if not refill_case.overlapping(state):
                raise RuntimeError('Metadata save did not overlap actual old-tail/new-inlet state')
            command = 'observe'
        offset = Path('wire.log').stat().st_size
        if command != 'observe':
            qmp_control('box-qmp1', command)
        with Path('refill-actor.log').open('a') as stream:
            firmware, expected_sha = profiles.CFS['G32-153']
            with (Path('firmware') / firmware).open('rb') as binary:
                actual_sha = hashlib.file_digest(binary, 'sha256').hexdigest()
            if actual_sha != expected_sha:
                raise RuntimeError('Unexpected genuine CFS application in refill case')
            print(json.dumps(dict(action=name, state=state, command=command,
                                  firmware_sha256=actual_sha, wire_offset=offset), sort_keys=True), file=stream)
        self.seen.append(name)

    def assert_complete(self):
        if self.seen != refill_case.ACTIONS:
            raise RuntimeError('Missing source-refill physical actions')


class Actions:
    def __init__(self, row):
        self.expected = (['external-out', 'external-in']
                         if profiles.scenario(row) == 'runout-active-cancel' else [])
        self.refill = RefillActions() if row.get('refill') else None
        self.link_reclaim = row.get('multicfs') == 'startup-link-reclaim'
        self.unit_count = profiles.unit_count(row) if self.link_reclaim else 0
        self.seen = []

    def observe(self, output):
        requests = [line.removeprefix('K2 ACTION ') for line in output.splitlines()
                    if line.startswith('K2 ACTION ')]
        if self.refill:
            self.refill.observe(requests)
            return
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
        if self.refill:
            self.refill.assert_complete()
            return
        if self.link_reclaim:
            if len(self.seen) != 2:
                raise RuntimeError('Missing scoped CFS link interventions')
            return
        if self.seen != self.expected:
            raise RuntimeError(f'Missing emulator interventions: {self.expected[len(self.seen):]}')
