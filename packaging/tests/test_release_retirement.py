import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import retire_release_request as recovery


class ReleaseRetirementTests(unittest.TestCase):
    def setUp(self):
        self.source = 'a' * 40
        self.root = self.run_metadata(recovery.REPOSITORY, 123, recovery.WORKFLOW, 'success')
        self.feed = self.run_metadata(recovery.FEED, 456, 'prepare-release.yml', 'failure')
        self.transport = Mock()
        self.transport.github_json.side_effect = self.api

    def run_metadata(self, repo, run_id, workflow, conclusion):
        return {
            'id': run_id, 'status': 'completed', 'conclusion': conclusion, 'head_sha': self.source,
            'event': 'workflow_dispatch', 'head_branch': 'main', 'head_repository': {'full_name': repo},
            'path': f'.github/workflows/{workflow}',
        }

    def api(self, repository, path):
        if path == 'actions/runs/123':
            return self.root
        if path == 'actions/runs/123/artifacts?per_page=100':
            return {'total_count': 1, 'artifacts': [{'name': 'workflow-dispatch-456-1'}]}
        self.assertEqual((repository, path), (recovery.FEED, 'actions/runs/456'))
        return self.feed

    def restore(self, name, folder, *_args, **_kwargs):
        self.assertEqual(name, 'workflow-dispatch-456-1')
        folder.mkdir()
        receipt = {'repository': recovery.FEED, 'workflow': 'prepare-release.yml',
                   'run_id': 456, 'ref': 'main', 'workflow_commit': self.source}
        (folder / 'dispatched-workflow.json').write_text(json.dumps(receipt))

    def test_retire_failed_feed_after_successful_handoff(self):
        with patch.object(recovery, 'restore', self.restore), patch.object(recovery, 'delete_owned_ref') as delete:
            recovery.retire('123', self.transport, 'token')
        delete.assert_called_once_with(recovery.REPOSITORY, 'heads/repo/release-request-123', self.source, 'token')

    def test_keep_lock_while_feed_is_active_or_successful(self):
        with patch.object(recovery, 'restore', self.restore), patch.object(recovery, 'delete_owned_ref') as delete:
            self.feed['status'] = 'in_progress'
            with self.assertRaisesRegex(ValueError, 'Wait for or cancel'):
                recovery.retire('123', self.transport, 'token')
            self.feed.update(status='completed', conclusion='success')
            with self.assertRaisesRegex(ValueError, 'Inspect the prepared feed'):
                recovery.retire('123', self.transport, 'token')
        delete.assert_not_called()
