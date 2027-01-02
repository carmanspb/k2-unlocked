"""Cold-discovered CFS address and physical toolhead evidence."""
import json
from pathlib import Path


def unit_uid(index):
    return f'4346534100000000000000{index + 10:02x}'


def mapping(count):
    if count not in (1, 2, 3, 4):
        raise ValueError('Unsupported CFS topology')
    return {0: 0, 1: 4 * (count - 1) + 1}


def evidence(count, addresses, selected=None):
    expected = {unit_uid(i) for i in range(count)}
    if set(addresses) != {str(i + 1) for i in range(count)} or set(addresses.values()) != expected:
        raise ValueError(f'Incorrect cold CFS enumeration: {addresses}')
    slots = mapping(count) if selected is None else selected
    if set(slots) != {0, 1} or len(set(slots.values())) != 2 or any(type(v) is not int or not 0 <= v < 4 * count for v in slots.values()):
        raise ValueError('Invalid selected CFS slots')
    # Scribbler's shared at_toolhead signal is 1 + 4 * physical unit + local slot,
    # not Klipper's auto-assigned address. Derive both ends from real persisted IDs.
    physical = []
    for slot in slots.values():
        uid = addresses[str(slot // 4 + 1)]
        index = next(i for i in range(count) if unit_uid(i) == uid)
        physical.append(1 + 4 * index + slot % 4)
    a, b = physical
    return {'units': count, 'addresses': addresses,
            'mapping': {str(tool): slot for tool, slot in slots.items()},
            'trace': [0, a, 0, b, 0, a, 0, b]}


def discover(count, box, path=Path('state/filament_box.json'), selected=None):
    addresses = json.loads(path.read_text())['addresses']
    result = evidence(count, addresses, selected)
    expected = list(range(1, count + 1))
    if [unit['address'] for unit in box['boxes'] if unit['online']] != expected:
        raise ValueError('Not all discovered CFS units are online')
    by_index = {slot['index']: slot for slot in box['slots']}
    for tool, index in (mapping(count) if selected is None else selected).items():
        slot = by_index.get(index, {})
        if not slot.get('present') or slot.get('external'):
            raise ValueError(f'Tool {tool} physical slot {index} is not available')
    return result
