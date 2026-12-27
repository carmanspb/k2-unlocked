import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

import controls
import profiles


class ExternalSensorInterventions(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(directory))
        row = next(r for r in profiles.matrix('K2Plus', 'guest', 'lifecycle')
                   if r['case'] == 'solo')
        self.actions = controls.Actions(row)

    def test_observed_once_and_in_order(self):
        with patch.object(controls, 'qmp_control') as qmp:
            self.actions.observe('K2 ACTION external-out\r\n')
            self.actions.observe('K2 ACTION external-out\r\n')
            self.actions.observe('K2 ACTION external-out\r\nK2 ACTION external-in\r\n')
            self.actions.assert_complete()
        self.assertEqual([c.args for c in qmp.call_args_list],
                         [('qmp', 'filament0=out'), ('qmp', 'filament0=in')])
        self.assertEqual(len(Path('actions.log').read_text().splitlines()), 2)

    def test_reject_incomplete_or_unexpected_actions(self):
        for value in ('external-in', 'reboot', 'external-out\nK2 ACTION external-out'):
            with self.subTest(value=value), patch.object(controls, 'qmp_control') as qmp:
                with self.assertRaises(RuntimeError):
                    self.actions.observe('K2 ACTION ' + value)
                qmp.assert_not_called()
        with self.assertRaises(RuntimeError):
            self.actions.assert_complete()
