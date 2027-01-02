"""Offline tests of receipt and action gates; none is firmware qualification."""
import copy
import hashlib
import json
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

import bus_faults
import controls
import nightly_coverage
import nightly_groups
import profiles
import refill_case as r


def frame(body):
    value = bytes.fromhex(body)
    return (value + bytes([bus_faults.crc(value[2:])])).hex()


def wire_pair(mask, when):
    return (f'rs485 {when:.3f} > {frame("f70104ff0800")}\n'
            f'rs485 {when + .01:.3f} < {frame("f701040008" + f"{mask:02x}")}\n')


def state(**changes):
    result = dict(version=r.VERSION, kind='firmware', unit='cfs', state='running', connected=True,
                  guest_time=1., shared_head_slot=1, spool=True, card=True, record='old-tag',
                  left_mm=1000, replacement_tip=0., old_tip=0., old_tail=-1., inlet_pin=0,
                  hub_pin=0, head_switch=True, replacement_unknown=False)
    result.update(changes)
    return result


def actor(a, b, c):
    result = [
        dict(action=r.ACTIONS[0], command='cfs1a=empty', state=state(), wire_offset=a),
        dict(action=r.ACTIONS[1], command='cfs1a=in',
             state=state(guest_time=2., spool=False, card=False, record='', old_tail=40.,
                         old_tip=1885., inlet_pin=1, replacement_unknown=True), wire_offset=b),
        dict(action=r.ACTIONS[2], command='observe',
             state=state(guest_time=3., card=False, record='', old_tail=60., old_tip=1885.,
                         replacement_tip=25., replacement_unknown=True), wire_offset=c)]
    for event in result:
        event['firmware_sha256'] = r.APPLICATION_SHA
    return result


def profile(slot, revision, material, color, **fields):
    return dict(slot=slot, identity=f'slot-{slot}', topology='e'*64, revision=revision*64,
                profile=dict(material=material, color=color, **fields))


def guest():
    old = profile(0, 'a', 'PLA', '#FFFFFF')
    target = profile(1, 'd', 'PLA', '#1E88E5')
    before = profile(0, 'b', '', '')
    saved = profile(0, 'c', 'PLA', '#1E88E5', name=r.CHANGES['name'], brand=r.CHANGES['brand'],
                    target_temperature=r.CHANGES['target_temp'])
    hotend = dict(slot=0, material='PLA', color='#FFFFFF', temperature=220)
    return dict(case=r.SCENARIO, fixture_sha256=hashlib.sha256(r.print_file().encode()).hexdigest(),
                old=old, target=target, before=before, saved=saved,
                old_hotend=hotend, after_hotend=copy.deepcopy(hotend),
                guards=dict(stale='profile_conflict', other='print_slot_locked', load='printing'),
                removed=dict(source_present=False, source_loaded=True, head=True, printing=True),
                before_live=dict(editable=[0], pending=True, source_loaded=True, head=True, chain=[]),
                after_live=dict(source_present=True, pending=False, source_loaded=True, head=True,
                                chain=[], printing=True), mapping_unchanged=True, edited_position=10,
                continued=dict(slot=1, tool=1, printing=True, position=20), resume=True,
                completed=True, final_profile=copy.deepcopy(saved))


def launch_inputs():
    return dict(
        commands=(f'./qemu -M creality-unit,board=cfs,index=1,box=0,desc=unit1,loader=fork/firmware/unit-boot/cfs.bin,'
                  f'program=firmware/{r.VERSION}.bin,link=world.cfs,store=store1 '
                  '-serial unix:box1,server=on,wait=off -qmp unix:box-qmp1,server=on,wait=off\n'
                  './qemu -M creality-t113,rs485-unit=stock:box1,cfs-link=world.cfs,cfs=cfs -serial stdio\n'),
        descriptor='unit uid version\nrefill-segments\n', boards='')


def guest_log():
    return r.MARKER + json.dumps(guest()) + '\nCFS tail ejection allowance: 3000 mm\n1A ran out; purging its leftover filament\n'


def sample_receipt():
    absent, present = wire_pair(2, 1.), wire_pair(3, 2.)
    records = actor(0, len(absent), len(absent+present))
    return r.receipt(guest_log(), '\n'.join(json.dumps(event) for event in records),
                     absent+present, **launch_inputs())


class RefillEvidence(unittest.TestCase):
    def test_real_row_scoped_and_not_promoted(self):
        rows = profiles.matrix('all', 'guest', 'nightly')
        row, = [item for item in rows if item.get('refill')]
        self.assertEqual(profiles.unit_count(row), 1)
        self.assertEqual(profiles.scenario(row), r.SCENARIO)
        self.assertIn(row, nightly_groups.job_partition(rows)['plus_faults'])
        self.assertFalse(any(x.get('refill') for x in profiles.matrix('all', 'guest', 'smoke')))
        self.assertEqual(r.APPLICATION_SHA, profiles.CFS['G32-153'][1])
        self.assertIn('RFID05', {item['id'] for item in nightly_coverage.required_gaps(rows)})
        self.assertIn(row['id'], next(item for item in nightly_coverage.coverage(rows)
                                     if item['id'] == 'RFID05')['rows'])

    def test_receipt_requires_actual_ordered_stock_reply_and_overlap(self):
        good = sample_receipt()
        self.assertTrue(r.valid_receipt(good))
        paths = [('absent', 'response'), ('present', 'response'), ('actor', 2, 'state', 'head_switch'),
                 ('actor', 2, 'state', 'replacement_tip'), ('actor', 2, 'firmware_sha256'),
                 ('guest', 'after_hotend', 'color'), ('guest', 'guards', 'load'),
                 ('guest', 'after_live', 'pending'), ('guest', 'final_profile', 'revision')]
        for path in paths:
            datum = copy.deepcopy(good)
            target = datum
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = None
            with self.subTest(path=path):
                self.assertFalse(r.valid_receipt(datum))
        self.assertFalse(r.receipt(guest_log(), '\n'.join(json.dumps(event) for event in good['actor']),
                                   wire_pair(3, 1.) + wire_pair(3, 2.), **launch_inputs()))
        self.assertFalse(r.direct_launch(**dict(launch_inputs(), descriptor='unit uid version\n')))
        self.assertFalse(r.direct_launch(**dict(launch_inputs(), boards='modeled responder')))
        self.assertFalse(r.presence_evidence(wire_pair(2, 1.), 0, 20, False))
        bad = wire_pair(2, 1.)[:-3] + '00\n'
        self.assertFalse(r.presence_evidence(bad, 0, len(bad), False))

    def test_fixture_has_actual_raster_and_a_single_planned_color_change(self):
        lines = r.print_file().splitlines()
        self.assertEqual([line for line in lines if line.startswith('T')], ['T0','T1'])
        self.assertEqual(sum(line.startswith('G1 X') and 'E2.432' in line for line in lines), 40)
        self.assertIn('END_PRINT', lines)
        self.assertFalse(any(line.startswith('G4') for line in lines))


class RefillActions(unittest.TestCase):
    def test_waits_for_geometric_clearance_and_records_both_controls(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(directory))
        Path('firmware').mkdir()
        name, digest = profiles.CFS['G32-153']
        # Host-side parser test only, never used or counted as genuine firmware.
        Path('firmware', name).write_bytes(b'offline control')
        action = controls.RefillActions()
        before, ready = actor(0, 2, 4)[0]['state'], actor(0, 2, 4)[1]['state']
        after = actor(0, 2, 4)[2]['state']
        pending = dict(ready, old_tail=10.)
        with (patch.object(controls, 'qmp_status'),
              patch.object(r, 'status', side_effect=[before, pending, ready, after]),
              patch.object(controls, 'qmp_control') as qmp,
              patch.object(controls.hashlib, 'file_digest',
                           return_value=type('Hash', (), {'hexdigest': lambda self: digest})())):
            Path('wire.log').write_text('')
            action.observe(r.ACTIONS[:1])
            Path('wire.log').write_text('12')
            action.observe(r.ACTIONS[:2])
            self.assertEqual(qmp.call_count, 1)
            action.observe(r.ACTIONS[:2])
            Path('wire.log').write_text('1234')
            action.observe(r.ACTIONS)
            action.assert_complete()
            self.assertEqual([call.args for call in qmp.call_args_list],
                             [('box-qmp1','cfs1a=empty'), ('box-qmp1','cfs1a=in')])
        self.assertTrue(r.valid_actor([json.loads(line) for line in Path('refill-actor.log').read_text().splitlines()]))


class RefillCapabilityTest(unittest.TestCase):
    def test_older_engine_fails_before_guest_and_runtime_shape_is_required(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, 'plant source'):
                r.require_plant_source(root)
            p = root/'qemu/hw/arm/cfs_board.c'; p.parent.mkdir(parents=True)
            p.write_text('legacy CFS')
            with self.assertRaisesRegex(ValueError, 'lacks the opt-in'):
                r.require_plant_source(root)
            p.write_text('strcmp(word, "refill-segments") refill_segments replacement_tip old_tail')
            r.require_plant_source(root)
        with self.assertRaisesRegex(ValueError, 'lacks the opt-in'):
            r.require_plant_status({'kind':'firmware','unit':'cfs'})
        segment=dict(replacement_tip=0,old_tip=1,old_tail=-1,replacement_unknown=False,inlet_pin=0)
        r.require_plant_status(dict(kind='firmware',unit='cfs',refill_segments=[segment]*4))
