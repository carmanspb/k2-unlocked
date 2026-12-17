import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from release_preflight import preflight

KLIPPER = 'k2-unlocked-klipper'
SERVICES = 'k2-unlocked-platform-services'
PROJECTS = {
    KLIPPER: {'repository': f'carmanspb/{KLIPPER}', 'package': KLIPPER},
    SERVICES: {'repository': f'carmanspb/{SERVICES}', 'services': ['k2-application-settings']},
}
PULL = {'number': 42, 'merge_commit_sha': 'klipper-fix', 'body': 'Requires: fixture'}


class ReleasePreflightTests(unittest.TestCase):
    def test_bed_debris_skips_failed_print_runner_requirement(self):
        watch = 'k2-unlocked-print-watch'
        projects = {**PROJECTS, watch: {'repository': 'carmanspb/' + watch,
                                       'package': 'k2-print-watch-model-bed-debris'}}
        plan = {'channel': 'beta', 'components': [watch], 'platform': False}
        resolver = SimpleNamespace(requirements=Mock(return_value=[
            (watch + '/k2-print-watch-model-failed-print', SERVICES + '/k2-print-watch', 70),
        ]))
        api = Mock(return_value={'object': {'sha': PULL['merge_commit_sha']}})
        with patch.dict(sys.modules, {'collect_release_requirements': resolver}), patch(
                'release_preflight.subprocess.check_output', return_value=json.dumps(PULL)):
            preflight(plan, projects, None, api)
        api.assert_called_once_with('carmanspb/' + watch, 'git/ref/heads/develop')

    def test_alpha_reports_provider_missing_from_develop_before_builds(self):
        plan = {'channel': 'alpha', 'components': [KLIPPER, SERVICES], 'platform': False}
        resolver = SimpleNamespace(requirements=Mock(return_value=[
            (KLIPPER, f'{SERVICES}/k2-application-settings', 70),
        ]))

        def api(repository, path):
            if path == 'git/ref/heads/develop':
                return {'object': {'sha': 'klipper-fix' if repository.endswith(KLIPPER) else 'services-develop'}}
            if path == 'pulls/70':
                return {'merged_at': '2026-12-11', 'merge_commit_sha': 'services-fix'}
            self.assertEqual(path, 'compare/services-fix...services-develop')
            return {'status': 'ahead' if self.synced else 'diverged'}

        with patch.dict(sys.modules, {'collect_release_requirements': resolver}), patch(
            'release_preflight.subprocess.check_output', side_effect=[json.dumps(PULL), '', json.dumps(PULL), ''],
        ):
            self.synced = False
            with self.assertRaisesRegex(ValueError, r'k2-application-settings.*#70.*develop'):
                preflight(plan, PROJECTS, None, api)
            self.synced = True
            preflight(plan, PROJECTS, None, api)
