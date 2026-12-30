import unittest

from source import branch


class Source(unittest.TestCase):
    def setUp(self):
        self.run = {'head_repository': {'full_name': 'carmanspb/k2-unlocked'},
                    'head_sha': 'a' * 40}
        self.identity = {'repository': 'carmanspb/k2-unlocked',
                         'workflow_commit': 'a' * 40}

    def test_release_channel_independent_of_workflow_branch(self):
        for workflow in ('main', 'develop'):
            for channel, expected in (('stable', 'main'), ('alpha', 'develop'), ('beta', 'develop')):
                with self.subTest(workflow=workflow, channel=channel):
                    run = dict(self.run, head_branch=workflow)
                    self.assertEqual(branch(run, dict(self.identity, channel=channel), ''), expected)

    def test_nightly_uses_develop(self):
        self.assertEqual(branch(self.run, {}, 'b' * 40), 'develop')

    def test_reject_unknown_channel_and_mismatched_identity(self):
        for changes in ({'channel': 'unknown'}, {'workflow_commit': 'c' * 40},
                        {'repository': 'other/repo'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                branch(self.run, {**self.identity, 'channel': 'stable', **changes}, '')
