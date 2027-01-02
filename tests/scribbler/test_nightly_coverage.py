import unittest
from nightly_coverage import OBLIGATIONS, coverage
from profiles import matrix


class NightlyCoverageTest(unittest.TestCase):
    def test_retains_all_historical_and_policy_obligations(self):
        keys = [o.key for o in OBLIGATIONS]
        self.assertEqual(len(keys), len(set(keys)))
        for prefix, count in (('BUS', 22), ('RFID', 7), ('RCV', 12)):
            self.assertTrue({f'{prefix}{n:02}' for n in range(1, count + 1)} <= set(keys))

    def test_all_planned_fault_rows_mapped_and_unsupported_not_passed(self):
        rows = matrix('all', 'guest', 'nightly')
        records = coverage(rows)
        mapped = {row for entry in records for row in entry['rows']}
        self.assertTrue({r['id'] for r in rows if r.get('fault')} <= mapped)
        multi = next(r for r in records if r['id'] == 'BUS09')
        self.assertEqual(len(multi['rows']), 3)
        self.assertTrue(all(r['state'] in ('planned', 'incomplete') for r in records))
        for key in ('BUS09', 'BUS13', 'BUS17', 'BUS22', 'RFID05', 'FEEDER', 'THERMAL'):
            self.assertEqual(next(r for r in records if r['id'] == key)['state'], 'incomplete')
