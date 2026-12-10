import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from firmware_version import bump


class FirmwareVersionTests(unittest.TestCase):
    def test_highest_component_change(self):
        before = {'platform': '0.1.0-alpha.1', 'packages': {'a': '1.0.0_alpha1-r0', 'b': '1.0.0-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '0.1.0', 'packages': {'a': '1.0.1-r0', 'b': '1.2.0-r0'}}), (0, 2, 0))

    def test_channel_only(self):
        before = {'platform': '0.1.0-alpha.1', 'packages': {'a': '1.0.0_alpha1-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '0.1.0', 'packages': {'a': '1.0.0-r0'}}), (0, 1, 0))

    def test_packaging_revision(self):
        before = {'platform': '0.1.0', 'packages': {'a': '1.0.0-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '0.1.0', 'packages': {'a': '1.0.0-r1'}}), (0, 1, 1))

    def test_major(self):
        before = {'platform': '0.1.0', 'packages': {'a': '1.0.0-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '1.0.0', 'packages': {'a': '1.0.0-r0'}}), (1, 0, 0))
