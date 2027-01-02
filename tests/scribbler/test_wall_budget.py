"""Host wall budget does not change any guest timeout or acceptance criterion."""
import os
import unittest
from unittest.mock import patch

import wall_budget


class WallBudget(unittest.TestCase):
    def test_existing_defaults_unchanged(self):
        with patch.dict(os.environ, {}, clear=True):
            for case, lifecycle, expected in (
                    ('cfs', False, 3600), ('solo', False, 2400),
                    ('solo', True, 3600), ('small', False, 900), ('zero', False, 900)):
                for genuine in (False, True):
                    row = dict(case=case, lifecycle=lifecycle, genuine=genuine, engine='guest')
                    self.assertEqual(wall_budget.seconds(row), expected)

    def test_only_explicit_bounded_genuine_guest_override(self):
        row = dict(case='cfs', genuine=True, engine='guest')
        with patch.dict(os.environ, {wall_budget.GENUINE_WALL_ENV: '10800'}):
            self.assertEqual(wall_budget.seconds(row), 10800)
            for wrong in (dict(row, genuine=False), dict(row, engine='host')):
                with self.assertRaisesRegex(ValueError, 'requires a genuine ARM guest'):
                    wall_budget.seconds(wrong)
        for value in ('3600', '14400', '19200', '19800'):
            self.assertEqual(wall_budget.seconds(row, value), int(value))
        for value in ('0', '3599', '19801', '1000000', '-1', '1.5', ' 3600', '', '１２００'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                wall_budget.seconds(row, value)
