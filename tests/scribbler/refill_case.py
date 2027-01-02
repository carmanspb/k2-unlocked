"""Historical #299: replace the inlet while its consumed tail is still printing.

No protocol-model response is manufactured. The host independently proves the
separated plant state and stock CFS presence replies; the guest exercises the
production versioned profile API and actual print lifecycle.
"""
import hashlib
import json
import math
import re

import bus_faults

SCENARIO = 'refill-source'
MARKER = 'K2 REFILL SOURCE '
ACTIONS = ['cfs-refill-empty', 'cfs-refill-in', 'cfs-refill-saved']
LOWER, UPPER = (140, 140), (192, 160)
CHANGES = dict(material='PLA', color='#1E88E5', brand='Refill control',
               name='Replacement inlet', target_temp=215)
VERSION = 'cfs0_050_G32-cfs0_000_153'
APPLICATION_SHA = '5b076563f474da1e8741ee88a9b019c2dcb1b7de6c1c651f201f1be61c345dea'


def print_file():
    """A real extrusion raster creates time/filament for physical tail travel.

    The first layer deposits ~97 mm filament, not an arbitrary dwell. T1 is
    the only subsequent tool: the intentionally distinct replacement profile
    must never be fed as the old white T0 material.
    """
    lines = ['; Scribbler #299 dedicated source-refill control',
             '; filament_type = PLA;PLA', '; filament_colour = #FFFFFF;#1E88E5',
             '; filament used [mm] = 100,30', '; nozzle_temperature = 220,220',
             '; nozzle_temperature_initial_layer = 220,220', '; enable_prime_tower = 0',
             '; single_extruder_multi_material = 1', '; flush_volumes_matrix = 0,116,200,0',
             'SET_PRINT_STATS_INFO TOTAL_LAYER=3',
             'START_PRINT EXTRUDER_TEMP=220 BED_TEMP=50 PRINT_MIN=140,140 PRINT_MAX=192,160',
             'T0', 'G90', 'G21', 'M83', 'SET_PRINT_STATS_INFO CURRENT_LAYER=1',
             'G1 Z1 F1200', 'G1 X140 Y140 F6000', 'G1 Z0.25 F1200']
    # 52 x .45 x .25 / area(1.75mm filament) = 2.432 mm per line.
    for index in range(40):
        lines.append(f'G1 X{192 if index % 2 == 0 else 140} E2.432 F1200')
        if index != 39:
            lines.append(f'G1 Y{140 + (index + 1) * .5:.1f} E0.0234')
    lines.extend(['M400', 'SET_PRINT_STATS_INFO CURRENT_LAYER=2', 'T1'])
    # Enough genuine deposition on each later layer to test pause/resume.
    for layer, z in ((2, .45), (3, .65)):
        if layer == 3:
            lines.append('SET_PRINT_STATS_INFO CURRENT_LAYER=3')
        lines.extend(['G1 Z1 F1200', 'G1 X160 Y140 F6000', f'G1 Z{z} F1200'])
        for index in range(20):
            lines.append(f'G1 X{184 if index % 2 == 0 else 160} E0.898 F1200')
            if index != 19:
                lines.append(f'G1 Y{140 + (index + 1) * .5:.1f} E0.0187')
        lines.append('M400')
    lines.extend(['G1 E-0.5 F1800', 'G1 E0.5 F1800', 'END_PRINT'])
    return '\n'.join(lines) + '\n'


def require_plant_source(fork):
    """Fail the refill row before boot when its exact emulator lacks the plant."""
    source = fork / 'qemu/hw/arm/cfs_board.c'
    if not source.is_file():
        raise ValueError('Missing genuine source-refill CFS plant source')
    text = source.read_text()
    required = ('strcmp(word, "refill-segments")', 'refill_segments',
                'replacement_tip', 'old_tail')
    if not all(marker in text for marker in required):
        raise ValueError('Selected Scribbler source lacks the opt-in genuine CFS refill plant')


def require_plant_status(raw):
    segments = raw.get('refill_segments', [])
    required = {'replacement_tip', 'old_tip', 'old_tail', 'replacement_unknown', 'inlet_pin'}
    if (raw.get('kind') != 'firmware' or raw.get('unit') != 'cfs'
            or len(segments) != 4 or not all(required <= set(segment) for segment in segments)):
        raise ValueError('Actual CFS endpoint lacks the opt-in refill plant status')


def status(raw):
    """Select actual firmware endpoint and independently sampled plant pins."""
    require_plant_status(raw)
    if (raw.get('state') != 'running' or raw.get('connected') is not True
            or raw.get('version') != VERSION or len(raw.get('refill_segments', [])) != 4
            or len(raw.get('slots', [])) != 4):
        raise ValueError('Missing opt-in genuine CFS refill plant capability')
    path, slot = raw['refill_segments'][0], raw['slots'][0]
    return dict(version=raw['version'], kind=raw['kind'], unit=raw['unit'],
                state=raw['state'], connected=raw['connected'], guest_time=raw['time'],
                shared_head_slot=raw['shared_head_slot'],
                spool=slot['spool'], card=slot['card'], record=slot['record'],
                left_mm=slot['left_mm'], **path)


def occupied(state):
    return state['head_switch'] is True and state['shared_head_slot'] == 1


def old_clear_inlet(state):
    return (occupied(state) and not state['spool'] and state['inlet_pin'] == 1
            and state['replacement_tip'] == 0 and state['old_tail'] >= 26)


def overlapping(state):
    return (occupied(state) and state['spool'] is True and state['inlet_pin'] == 0
            and 15 <= state['replacement_tip'] <= 214
            and state['old_tail'] >= state['replacement_tip'] + 1
            and state['replacement_unknown'] is True
            and not state['card'] and state['record'] == '')


def presence_evidence(wire, lower, upper, present):
    """Find one correlated stock 0x08 inlet query/reply in the action window."""
    frames = bus_faults.wire_observations(wire)
    for index, (offset, when, side, request) in enumerate(frames):
        if not lower <= offset < upper or side != '>' or not bus_faults.valid(request):
            continue
        if (len(request) != 7 or request[1] != 1 or request[4:-1] != b'\x08\x00'):
            continue
        for next_index in range(index + 1, len(frames)):
            end, time, direction, reply = frames[next_index]
            if end >= upper or direction == '>':
                break
            if (bus_faults.valid(reply) and len(reply) == 7 and reply[1] == 1
                    and reply[3:5] == b'\x00\x08' and not (reply[5] & 0xf0)
                    and bool(reply[5] & 1) == present and time >= when):
                return dict(request=request.hex(), response=reply.hex(),
                            request_offset=offset, response_offset=end,
                            request_time=when, response_time=time)
    return {}


def valid_wire_pair(pair, lo, hi, present):
    try:
        req, resp = (bytes.fromhex(pair[key]) for key in ('request', 'response'))
        return (bus_faults.valid(req) and bus_faults.valid(resp)
                and len(req) == len(resp) == 7 and req[1] == resp[1] == 1
                and req[4:-1] == b'\x08\x00' and resp[3:5] == b'\x00\x08'
                and not (resp[5] & 0xf0) and bool(resp[5] & 1) == present
                and lo <= pair['request_offset'] < pair['response_offset'] < hi
                and pair['request_time'] <= pair['response_time'])
    except (KeyError, TypeError, ValueError):
        return False


def valid_actor(events):
    try:
        if [event['action'] for event in events] != ACTIONS:
            return False
        a, b, c = events
        offsets = [event['wire_offset'] for event in events]
        states = [event['state'] for event in events]
        if (not all(type(off) is int and off >= 0 for off in offsets)
                or not offsets[0] < offsets[1] < offsets[2]
                or any(event['firmware_sha256'] != APPLICATION_SHA for event in events)
                or not all(s['version'] == VERSION and s['kind'] == 'firmware' and s['unit'] == 'cfs'
                           and s['state'] == 'running' and s['connected'] is True
                           and type(s['guest_time']) in (int, float) and math.isfinite(s['guest_time']) for s in states)
                or not states[0]['guest_time'] <= states[1]['guest_time'] <= states[2]['guest_time']):
            return False
        first, empty, new = states
        return (occupied(first) and first['spool'] is True and first['inlet_pin'] == 0
                and first['old_tail'] == -1 and first['replacement_tip'] == 0
                and old_clear_inlet(empty) and overlapping(new)
                and new['old_tail'] >= empty['old_tail']
                and a['command'] == 'cfs1a=empty' and b['command'] == 'cfs1a=in'
                and c['command'] == 'observe')
    except (KeyError, TypeError, ValueError):
        return False


def valid_guest(proof):
    try:
        old, target = proof['old'], proof['target']
        before, saved = proof['before'], proof['saved']
        hotend = proof['old_hotend']
        return (
            proof['case'] == SCENARIO
            and proof['fixture_sha256'] == hashlib.sha256(print_file().encode()).hexdigest()
            and old['slot'] == 0 and target['slot'] == 1
            and old['profile']['material'] == target['profile']['material'] == 'PLA'
            and old['profile']['color'] == '#FFFFFF'
            and target['profile']['color'] == '#1E88E5'
            and old['topology'] == target['topology'] == before['topology'] == saved['topology']
            and old['identity'] == before['identity'] == saved['identity']
            and all(re.fullmatch('[0-9a-f]{64}', profile['revision'])
                    for profile in (old, target, before, saved))
            and re.fullmatch('[0-9a-f]{64}', old['topology'])
            and len({old['revision'], before['revision'], saved['revision']}) == 3
            and before['slot'] == saved['slot'] == 0
            and not before['profile']['material'] and not before['profile']['color']
            and all(saved['profile'][key] == value for key, value in CHANGES.items() if key != 'target_temp')
            and saved['profile']['target_temperature'] == CHANGES['target_temp']
            and hotend['slot'] == 0 and hotend['material'] == 'PLA'
            and hotend['color'] == '#FFFFFF' and hotend['temperature'] == 220
            and proof['after_hotend'] == hotend
            and proof['guards'] == dict(stale='profile_conflict', other='print_slot_locked', load='printing')
            and proof['removed'] == dict(source_present=False, source_loaded=True, head=True, printing=True)
            and proof['before_live'] == dict(editable=[0], pending=True, source_loaded=True, head=True, chain=[])
            and proof['after_live'] == dict(source_present=True, pending=False, source_loaded=True,
                                           head=True, chain=[], printing=True)
            and proof['mapping_unchanged'] is True
            and proof['continued']['slot'] == 1 and proof['continued']['tool'] == 1
            and proof['continued']['printing'] is True
            and type(proof['continued']['position']) is int and type(proof['edited_position']) is int
            and proof['continued']['position'] > proof['edited_position'] >= 0
            and proof['resume'] is True and proof['completed'] is True
            and proof['final_profile']['identity'] == saved['identity']
            and proof['final_profile']['revision'] == saved['revision']
            and proof['final_profile']['profile'] == saved['profile'])
    except (KeyError, TypeError, ValueError):
        return False


def direct_launch(commands, descriptor, boards):
    """The direct CFS program is the sole responder for this unit."""
    unit = [line for line in commands.splitlines() if 'creality-unit,board=cfs,' in line]
    guest = [line for line in commands.splitlines() if 'creality-t113,' in line]
    return (len(unit) == len(guest) == 1
            and 'board=cfs,index=1,box=0,desc=unit1,' in unit[0]
            and f'program=firmware/{VERSION}.bin,link=world.cfs,store=store1' in unit[0]
            and '-serial unix:box1,server=on,wait=off' in unit[0]
            and '-qmp unix:box-qmp1,server=on,wait=off' in unit[0]
            and re.search(r'rs485-unit=[^ ,]*:box1(?:,| )', guest[0]) is not None
            and 'cfs-link=world.cfs,cfs=cfs' in guest[0]
            and descriptor.splitlines().count('refill-segments') == 1
            and not boards.strip())


def receipt(output, actor_text, wire, *, commands, descriptor, boards):
    try:
        records = re.findall(r'^' + re.escape(MARKER) + r'(.+)$', output, re.M)
        if (len(records) != 1 or not direct_launch(commands, descriptor, boards)
                or 'CFS tail ejection allowance:' not in output
                or 'purging its leftover filament' not in output):
            return {}
        guest = json.loads(records[0])
        events = [json.loads(line) for line in actor_text.splitlines()]
        if not valid_guest(guest) or not valid_actor(events):
            return {}
        a, b, c = [event['wire_offset'] for event in events]
        absent = presence_evidence(wire, a, b, False)
        present = presence_evidence(wire, b, c, True)
        result = dict(guest=guest, actor=events, absent=absent, present=present,
                      direct_program=True, old_tail_purge=True,
                      descriptor_sha256=hashlib.sha256(descriptor.encode()).hexdigest(),
                      wire_sha256=hashlib.sha256(wire.encode('latin1')).hexdigest(),
                      scope='genuine-stock-CFS-one-unit-untagged-replacement')
        return result if valid_receipt(result) else {}
    except (TypeError, ValueError, KeyError):
        return {}


def valid_receipt(result):
    try:
        events = result['actor']
        if (result['scope'] != 'genuine-stock-CFS-one-unit-untagged-replacement'
                or not valid_guest(result['guest']) or not valid_actor(events)
                or result['direct_program'] is not True or result['old_tail_purge'] is not True
                or not all(re.fullmatch('[0-9a-f]{64}', result[key])
                           for key in ('wire_sha256', 'descriptor_sha256'))):
            return False
        a, b, c = [event['wire_offset'] for event in events]
        return (valid_wire_pair(result['absent'], a, b, False)
                and valid_wire_pair(result['present'], b, c, True))
    except (TypeError, ValueError, KeyError):
        return False
