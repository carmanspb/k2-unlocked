import unittest
from nightly_groups import proposed_groups, validate_case_boundaries
from profiles import matrix
from bus_faults import CASES


class GroupProposalTest(unittest.TestCase):
    def test_no_case_removed_or_terminal_shared(self):
        rows = matrix('all','guest','nightly')
        groups = proposed_groups(rows)
        cases = [case for g in groups for case in g['cases']]
        self.assertEqual(len(groups),37)
        self.assertEqual(len(cases),len(set(cases)))
        self.assertEqual(set(cases), {r['id'] for r in rows})
        terminal = {r['id'] for r in rows if r.get('fault') and CASES[r['fault']][2] != 'complete'}
        self.assertTrue(all(len(g['cases']) == 1 for g in groups if terminal.intersection(g['cases'])))
        self.assertFalse(any(g['qualified'] for g in groups))

    def test_case_boundary_independence(self):
        group = {'cases':['a','b'],'shared_boot':True}
        a = dict(case_id='a',guest_id='g',start_offset=0,end_offset=10,passed=True,
                 fresh_authority=True,actor_stopped=True,no_pending_lease=True)
        b = dict(a,case_id='b',start_offset=11,end_offset=20)
        self.assertTrue(validate_case_boundaries(group,[a,b]))
        for changes in ({'start_offset':9},{'guest_id':'other'},{'passed':False},
                        {'no_pending_lease':False},{'actor_stopped':False},{'fresh_authority':False}):
            self.assertFalse(validate_case_boundaries(group,[a,dict(b,**changes)]))
        self.assertFalse(validate_case_boundaries(group,[a]))

    def test_partition_has_no_extra_boots_and_independent_calibration_dependencies(self):
        from nightly_groups import job_partition
        rows = matrix('all','guest','nightly')
        groups = job_partition(rows)
        self.assertEqual((len(groups['ordinary']),len(groups['plus_faults']),len(groups['pro_faults'])),(22,15,3))
        all_rows = [groups['plus_producer'], groups['pro_producer']] + groups['ordinary'] + groups['plus_faults'] + groups['pro_faults']
        self.assertEqual(sorted(r['id'] for r in all_rows),sorted(r['id'] for r in rows))
        self.assertTrue(all(r['main']=='PLUS' for r in groups['plus_faults']))
        self.assertTrue(all(r['main']=='PRO32' for r in groups['pro_faults']))
        regular = matrix('all','guest','smoke')
        self.assertEqual(job_partition(regular)['ordinary'],regular)
        bad = [dict(r, nozzle='HEAD50') if r['id'].endswith('-active-crc') and r['main']=='PLUS' else r for r in rows]
        with self.assertRaises(ValueError):
            job_partition(bad)

    def test_local_adaptive_diagnostic_never_enters_nightly_matrix(self):
        import os
        from unittest.mock import patch
        from profiles import images,scenario
        rows = matrix('all','guest','nightly')
        base = next(r for r in rows if r['id']=='guest-PLUS-HEAD30-cfs-G32-153')
        row = dict(base,id=base['id']+'-adaptive-diagnostic',adaptive_diagnostic=True)
        self.assertNotIn(row,rows)
        self.assertEqual(scenario(row),'adaptive-diagnostic')
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(ValueError,'local genuine Plus control only'):
                images(row)
            with patch.dict(os.environ,{'SCRIBBLER_LOCAL_ADAPTIVE_DIAGNOSTIC':'1'}):
                with self.assertRaisesRegex(ValueError,'Missing or mismatched'):
                    images(row)
                with self.assertRaisesRegex(ValueError,'Unsupported profile'):
                    images(dict(row,nozzle='HEAD50'))
