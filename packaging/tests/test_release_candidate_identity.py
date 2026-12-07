"""Keep distribution versions tied to actual assembly commits and active requests."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prepare_candidate_inputs import candidate_version
from release_candidate_identity import identity, request_active


class ReleaseIdentityTests(unittest.TestCase):
    def candidate(self, **changes):
        return {'schema_version': 1, 'channel': 'alpha', 'full_firmware': True, **changes}

    def identity(self, candidate, version):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'candidate.json'
            path.write_text(json.dumps(candidate))
            result = identity(path, 'a' * 40, version)
            self.assertEqual(result['candidate_sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
            return result

    def test_version_can_be_calculated_after_the_integration_pr_merges(self):
        candidate = self.candidate()
        self.assertIsNone(candidate_version(candidate, required=False))
        result = self.identity(candidate, '1.2.0-alpha.3')
        self.assertEqual(result['version'], '1.2.0-alpha.3')
        self.assertEqual(result['source_commit'], 'a' * 40)

    def test_explicit_legacy_version_is_an_assertion(self):
        candidate = self.candidate(version='1.2.0-alpha.2')
        self.assertEqual(self.identity(candidate, '1.2.0-alpha.2')['version'], '1.2.0-alpha.2')
        with self.assertRaisesRegex(ValueError, 'expected version'):
            self.identity(candidate, '1.2.0-alpha.3')

    def test_component_only_update_does_not_allocate_a_distribution_version(self):
        result = self.identity(self.candidate(full_firmware=False), '')
        self.assertIsNone(result['version'])
        with self.assertRaisesRegex(ValueError, 'does not allocate'):
            self.identity(self.candidate(full_firmware=False), '1.2.0-alpha.1')

    def test_calculated_version_still_must_match_the_channel(self):
        for candidate, version in [(self.candidate(), '1.2.0-beta.1'),
                                   (self.candidate(channel='stable'), '1.2.0-alpha.1')]:
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'differs from release channel'):
                self.identity(candidate, version)

    def test_optional_version_does_not_bypass_selection_validation(self):
        for candidate in [self.candidate(channel='rc'), self.candidate(full_firmware='true'), self.candidate(version=None)]:
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                candidate_version(candidate, required=False)

    def test_completed_request_skips_automatic_reassembly(self):
        candidate = self.candidate(orchestration={'request_id': 123, 'workflow_commit': 'b' * 40})
        self.assertTrue(request_active(candidate, lambda run_id: 'b' * 40))
        self.assertFalse(request_active(candidate, lambda run_id: None))
        with self.assertRaisesRegex(ValueError, 'differs from the coordinator'):
            request_active(candidate, lambda run_id: 'c' * 40)

    def test_invalid_coordinator_identity_is_rejected(self):
        for request in [{}, {'request_id': True, 'workflow_commit': 'b' * 40},
                        {'request_id': 123, 'workflow_commit': 'main'}]:
            with self.subTest(request=request), self.assertRaises(ValueError):
                request_active(self.candidate(orchestration=request), lambda run_id: 'b' * 40)

    def test_reference_visibility_error_is_not_treated_as_completed(self):
        import subprocess
        from unittest.mock import patch
        from release_candidate_identity import request_reference
        missing = subprocess.CompletedProcess([], 1, '', 'gh: Reference does not exist (HTTP 404)')
        denied = subprocess.CompletedProcess([], 1, '', 'gh: Resource not accessible (HTTP 403)')
        with patch('release_candidate_identity.subprocess.run', return_value=missing):
            self.assertIsNone(request_reference('carmanspb/k2-unlocked', 123))
        with patch('release_candidate_identity.subprocess.run', return_value=denied), \
                self.assertRaises(subprocess.CalledProcessError):
            request_reference('carmanspb/k2-unlocked', 123)
