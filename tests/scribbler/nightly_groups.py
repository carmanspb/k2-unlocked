"""Candidate shared-boot groups; keep case verdicts independent.

These groups are proposals until actual guest boundary receipts qualify.
Terminal cases and baseline rows never share live guest state. The scheduler
can pack separate boots later using measured runner duration, not guessed cost.
"""
from bus_faults import CASES


# Both groups use only the existing Plus/HEAD30 one-CFS frozen fixture. Each
# retains separate per-case actor, receiver, lease and state evidence.
COMPATIBLE = (
    ('startup-cfs-delay', 'active-crc', 'active-chatter', 'tool-change-cfs-delay'),
    ('standby-crc', 'standby-mdly', 'standby-daemon-restart'),
)


def proposed_groups(rows):
    """Return candidate boot groups without changing the executable matrix."""
    result = []
    consumed = set()
    matching = {row['fault']: row for row in rows if row.get('fault')
                and row['main'] == 'PLUS' and row['nozzle'] == 'HEAD30' and row['box'] == 'G32-153'}
    for cases in COMPATIBLE:
        if all(case in matching for case in cases):
            selected = [matching[case] for case in cases]
            ids = [row['id'] for row in selected]
            assert all(CASES[row['fault']][2] == 'complete' for row in selected)
            result.append({'id': 'plus-' + cases[0] + '-group', 'cases': ids,
                           'shared_boot': True, 'qualified': False})
            consumed.update(ids)
    result.extend({'id': row['id'], 'cases': [row['id']], 'shared_boot': False,
                   'qualified': False} for row in rows if row['id'] not in consumed)
    return result


def validate_case_boundaries(group, results):
    """Require a clean admission snapshot and an individual causal verdict.

    The actor must supply exact initial and final offsets (same raw receiver
    stream), verified authority, and no pending lease or actor at each reset.
    Across shared boots, a paired restart may change service instance but a
    stale epoch or pending operation must never carry into the next case.
    """
    if [item.get('case_id') for item in results] != group['cases']:
        return False
    prior_end, prior_guest = -1, None
    for item in results:
        start, end = item.get('start_offset'), item.get('end_offset')
        guest = item.get('guest_id')
        if (not isinstance(guest, str) or not guest or type(start) is not int or type(end) is not int
                or start < 0 or end <= start or item.get('passed') is not True
                or item.get('fresh_authority') is not True or item.get('actor_stopped') is not True
                or item.get('no_pending_lease') is not True):
            return False
        if prior_guest is not None and group['shared_boot'] and (guest != prior_guest or start < prior_end):
            return False
        prior_end, prior_guest = end, guest
    return True


PRODUCERS = {
    'plus': 'guest-PLUS-HEAD30-cfs-G32-153',
    'pro': 'guest-PRO32-HEAD50-cfs-G32-153',
}
NO_MESH_FAULTS = {'standby-daemon-crash', 'standby-daemon-hang', 'startup-owner-loss'}


def job_partition(rows):
    """Keep exactly one execution of each row, with distinct profile dependencies."""
    if not any(row.get('genuine') for row in rows):
        return dict(ordinary=rows, plus_producer={}, pro_producer={}, plus_faults=[], pro_faults=[])
    if not all(row.get('genuine') for row in rows):
        raise ValueError('Mixed nightly modes')
    by_id = {row['id']: row for row in rows}
    if len(by_id) != len(rows) or not all(key in by_id for key in PRODUCERS.values()):
        raise ValueError('Missing exact genuine calibration producer')
    groups = dict(ordinary=[], plus_faults=[], pro_faults=[],
                  plus_producer=by_id[PRODUCERS['plus']], pro_producer=by_id[PRODUCERS['pro']])
    for row in rows:
        if row['id'] in PRODUCERS.values():
            continue
        if not row.get('refill') and (not row.get('fault') or row['fault'] in NO_MESH_FAULTS):
            groups['ordinary'].append(row)
            continue
        key = 'plus' if row['main'] == 'PLUS' else 'pro'
        producer = groups[f'{key}_producer']
        fields = ('model', 'main', 'nozzle', 'case', 'box', 'engine')
        if (any(row[field] != producer[field] for field in fields)
                or row.get('extruder_variant', '023') != producer.get('extruder_variant', '023')):
            raise ValueError('Fault profile does not match its measured calibration producer')
        groups[f'{key}_faults'].append(row)
    return groups


if __name__ == '__main__':
    import sys
    import json
    print(json.dumps(job_partition(json.load(sys.stdin)), separators=(',', ':')))
