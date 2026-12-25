"""Release preparation and provenance edge cases."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_inventory import inspect_drafts, inventory, releases
from release_provenance import evidence, render


class ReleaseChecks(unittest.TestCase):
    def test_preflight_collects_failures(self):
        projects = {k: {'repository': k} for k in ('disabled', 'missing', 'unpromoted')}

        def api(repo, path):
            if repo == 'missing':
                raise subprocess.CalledProcessError(1, ['gh'])
            return {'state': 'disabled' if repo == 'disabled' else 'active', 'object': {'sha': 'main'}}

        plan = dict(channel='stable', components=list(projects), platform=False)
        with self.assertRaises(ValueError) as failure:
            inventory(plan, projects, api, Mock(side_effect=ValueError('no promotion')))
        for repo in projects:
            self.assertIn(repo, str(failure.exception))

    def test_independent_model_prefixes_and_draft_conflicts(self):
        draft = dict(tag_name='bed-v1.1.0', draft=True, prerelease=False, target_commitish='abc')
        self.assertEqual(inspect_drafts([draft], 'bed-v', 'abc'), [])
        self.assertEqual(inspect_drafts([draft, draft], 'other-v', 'abc'), [])
        self.assertIn('duplicate', inspect_drafts([draft, draft], 'bed-v', 'abc')[0])
        self.assertTrue(inspect_drafts([dict(draft, prerelease=True)], 'bed-v', 'abc'))

    def test_pagination(self):
        api = Mock(side_effect=[[{}] * 100, [{'draft': True}]])
        self.assertEqual(list(releases('repo', api))[-1], {'draft': True})

    def test_matrix_skips_do_not_hide_a_success(self):
        def job(state):
            return dict(conclusion='success', steps=[dict(name='Alpine', conclusion=state)])
        self.assertIn('Platform prepared', evidence([job('success'), job('skipped')]))
        self.assertEqual(evidence([]), 'Unknown')

    def test_report_links_exact_attempt_and_reports_reuse(self):
        source = dict(run_id=42, run_attempt=2, source_commit='src', workflow_commit='merge',
                      repository='owner/example', sha256='hash', artifact_id=67)
        selected = dict(channel='stable', components={'app': source}, orchestration={'request_id': 10},
                        platform={'version': '2.0.2'}, version_inputs={'packages': {'app': '3.1.0-r0'}},
                        feed={'release_tag': 'feed', 'bundle_sha256': 'digest'})
        steps = [dict(name='Build component payload on a verified reuse miss', conclusion='skipped'),
                 dict(name='Restore verified bytes and checksum expectations', conclusion='success')]
        report = render(selected, {'app': {'package': 'app'}}, lambda _: [dict(conclusion='success', steps=steps)])
        for value in ['src', 'merge', '3.1.0-r0', '42/attempts/2', 'hash', 'Verified reuse']:
            self.assertIn(value, report)
