"""Validate cold CFS identity evidence and multi-unit launch arguments."""
import json
import tempfile
import unittest
from contextlib import ExitStack, chdir
from pathlib import Path
from unittest.mock import MagicMock, patch

import box
import profiles
import report
import topology


class Topology(unittest.TestCase):
    def test_four_units_use_discovered_addresses_not_launch_order(self):
        # Physical launch order can differ from actual RS-485 enumeration order.
        addresses = {str(address): topology.unit_uid(index)
                     for address, index in enumerate([2, 1, 3, 0], 1)}
        result = topology.evidence(4, addresses)
        self.assertEqual(result['mapping'], {'0': 0, '1': 13})
        self.assertEqual(result['trace'], [0, 9, 0, 2, 0, 9, 0, 2])
        row = next(row for row in profiles.matrix('K2Pro', 'guest', 'cfs')
                   if profiles.unit_count(row) == 4)
        output = 'K2 TOPOLOGY ' + json.dumps(result) + '\n'
        self.assertEqual(report.topology_record(row, output), result)
        self.assertTrue(report.valid_trace(row, result, {'slots': result['trace']}))
        self.assertFalse(report.valid_trace(row, result, {'slots': report.CFS_TRACE}))
        self.assertFalse(report.topology_record(row, output + output))

    def test_mismatched_or_missing_identity_rejected(self):
        for addresses in ({'1': topology.unit_uid(0)}, {'1': topology.unit_uid(0),
                          '2': topology.unit_uid(0)}, {'1': topology.unit_uid(0), '3': topology.unit_uid(1)}):
            with self.subTest(addresses=addresses), self.assertRaises(ValueError):
                topology.evidence(2, addresses)

    def test_cold_discovery_requires_online_and_selected_physical_slots(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(directory))
        Path('state').mkdir()
        path = Path('state/filament_box.json')
        path.write_text(json.dumps({'addresses': {'1': topology.unit_uid(0), '2': topology.unit_uid(1)}}))
        status = {'boxes': [{'address': 1, 'online': True}, {'address': 2, 'online': True}],
                  'slots': [{'index': 0, 'present': True}, {'index': 5, 'present': True}]}
        found = topology.discover(2, status)
        self.assertEqual(found['mapping'], {'0': 0, '1': 5})
        status['boxes'][1]['online'] = False
        with self.assertRaisesRegex(ValueError, 'online'):
            topology.discover(2, status)
        status['boxes'][1]['online'] = True
        status['slots'][1]['present'] = False
        with self.assertRaisesRegex(ValueError, 'not available'):
            topology.discover(2, status)

    def test_distinct_four_unit_launch_and_single_shared_bus(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(directory))
        commands = []
        stack = self.enterContext(ExitStack())

        def start(_, key, command):
            commands.append(command)
            return MagicMock()

        printer = ['./qemu', '-M', 'creality-t113']
        with patch.object(Path, 'is_socket', return_value=True):
            procs = box.connect(stack, start, 'G32-153', printer, 4)
        self.assertEqual(list(procs), ['box1', 'box2', 'box3', 'box4'])
        self.assertIn('rs485-unit=box1:box2:box3:box4', printer[2])
        for index, cmd in enumerate(commands):
            machine = cmd[cmd.index('-M') + 1]
            self.assertIn(f'index={index + 1},box={index},desc=unit{index + 1}', machine)
            self.assertIn(f'flash=flash{index + 1}', machine)
            self.assertIn(f'store=store{index + 1}', machine)
            self.assertIn('link=world.cfs', machine)
            self.assertIn(topology.unit_uid(index), Path(f'unit{index + 1}').read_text())

    def test_cfs_preserves_genuine_controller_links_and_fault_peer_seam(self):
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        with ExitStack() as stack, patch.object(Path, 'is_socket', return_value=True):
            printer = ['./qemu', '-M', 'creality-t113,rs485-unit=motor:rfid,screen=480x800']
            box.connect(stack, MagicMock(), 'G32-153', printer)
            self.assertIn('rs485-unit=motor:rfid:box1,cfs-link=world.cfs,cfs=cfs', printer[2])
            self.assertTrue(printer[2].endswith(',screen=480x800'))
            self.assertEqual(printer[2].count('rs485-unit='), 1)
