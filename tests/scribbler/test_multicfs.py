"""Planning, per-unit isolation, and evidence barriers; no guest pass claim."""
import json
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

import controls
import profiles
import report
import topology
from nightly_coverage import required_gaps


class MultiCFS(unittest.TestCase):
    def setUp(self):
        rows = profiles.matrix('all', 'guest', 'nightly')
        self.historical = next(r for r in rows if r.get('multicfs') == 'second-print')
        self.reclaim = next(r for r in rows if r.get('multicfs') == 'startup-link-reclaim')
        self.assertEqual(self.historical['multicfs'], 'second-print')
        self.assertEqual(self.reclaim['multicfs'], 'startup-link-reclaim')
        self.assertFalse(any(r.get('multicfs') for r in profiles.matrix('all', 'guest', 'all')))

    def test_scope_and_exact_topology(self):
        self.assertEqual(profiles.unit_count(self.historical), 3)
        self.assertEqual(profiles.unit_count(self.reclaim), 4)
        for changes in ({'genuine': False}, {'cfs_units': 4}, {'box': 'G30-150'}):
            with self.assertRaises(ValueError):
                profiles.unit_count(dict(self.historical, **changes))
        self.assertTrue({'BUS03','BUS04','BUS09','BUS11','BUS22'} <=
                        {r['id'] for r in required_gaps(profiles.matrix('all','guest','nightly'))})

    def test_historical_mapping_uses_detected_address_not_physical_order(self):
        addresses = {str(i + 1): topology.unit_uid(v) for i, v in enumerate((2, 0, 1))}
        first = topology.evidence(3, addresses)
        second = topology.evidence(3, addresses, {0:4,1:5})
        self.assertEqual(second['trace'], [0,1,0,2,0,1,0,2])
        result = dict(case='second-print', units=3, first=first, second=second, completed=2,
                      scope='stock-traffic-no-forced-overflow')
        serial = 'K2 TOPOLOGY '+json.dumps(first)+'\nK2 MULTICFS '+json.dumps(result)+'\n'
        self.assertEqual(report.multicfs_receipt(self.historical, serial), result)
        trace = dict(slots=first['trace'] + second['trace'])
        self.assertTrue(report.valid_trace(self.historical, first, trace, result))
        self.assertFalse(report.valid_trace(self.historical, first, dict(slots=second['trace']), result))
        self.assertFalse(report.valid_trace(self.historical, first, trace, dict(result, completed=1)))

    def test_only_targeted_board_qmp_is_used(self):
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        actor = controls.Actions(self.reclaim)
        with patch.object(controls, 'qmp_control') as qmp:
            actor.observe('K2 ACTION cfs-link-off-2\n')
            actor.observe('K2 ACTION cfs-link-off-2\n')
            actor.observe('K2 ACTION cfs-link-off-2\nK2 ACTION cfs-link-on-2\n')
            actor.assert_complete()
            self.assertEqual([c.args for c in qmp.call_args_list],
                             [('box-qmp2','cfs1=off'),('box-qmp2','cfs1=on')])
            actions = Path('actions.log').read_text()
        addresses = {str(i + 1): topology.unit_uid(v) for i,v in enumerate((0,2,3,1))}
        first = topology.evidence(4, addresses)
        result = dict(case='startup-link-reclaim', units=4, addresses=addresses,
                      recovered=addresses, physical=2, offline=4, online_during=[1,2,3],
                      rejected=True,no_job=True,same_uid=True,scope='uart-link-only')
        serial = 'K2 TOPOLOGY '+json.dumps(first)+'\nK2 MULTICFS '+json.dumps(result)+'\n'
        self.assertEqual(report.multicfs_receipt(self.reclaim, serial, actions), result)
        self.assertFalse(report.multicfs_receipt(self.reclaim, serial, actions.replace('box-qmp2','box-qmp3')))
        self.assertFalse(report.valid_multicfs(self.reclaim, dict(result,scope='power-cycle'), first))
        for invalid in ('cfs-link-on-2','cfs-link-off-5',
                        'cfs-link-off-2\nK2 ACTION cfs-link-on-3'):
            with patch.object(controls, 'qmp_control') as qmp, self.assertRaises(RuntimeError):
                controls.Actions(self.reclaim).observe('K2 ACTION '+invalid)
            qmp.assert_not_called()
