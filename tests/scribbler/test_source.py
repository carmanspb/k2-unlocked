from pathlib import Path
import tempfile
import unittest

from source import branch, verify_abi


class Source(unittest.TestCase):
    def setUp(self):
        self.run = {'head_repository': {'full_name': 'carmanspb/k2-unlocked'},
                    'head_sha': 'a' * 40}
        self.identity = {'repository': 'carmanspb/k2-unlocked',
                         'workflow_commit': 'a' * 40}

    def test_release_channel_independent_of_workflow_branch(self):
        for workflow in ('main', 'develop'):
            for channel in ('stable', 'alpha', 'beta'):
                with self.subTest(workflow=workflow, channel=channel):
                    run = dict(self.run, head_branch=workflow)
                    self.assertEqual(branch(run, dict(self.identity, channel=channel), ''), 'main')

    def test_nightly_uses_main(self):
        self.assertEqual(branch(self.run, {}, 'b' * 40), 'main')

    def test_reject_unknown_channel_and_mismatched_identity(self):
        for changes in ({'channel': 'unknown'}, {'workflow_commit': 'c' * 40},
                        {'repository': 'other/repo'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                branch(self.run, {**self.identity, 'channel': 'stable', **changes}, '')


    def test_nightly_native_abi_requires_matching_packaged_client(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            packaged, nightly = root / 'packaged', root / 'nightly'
            for tree in (packaged, nightly):
                (tree / 'extras').mkdir(parents=True)
            verify_abi(packaged, nightly)
            client = 'extras/k2_hardware_bus_client.py'
            (packaged / client).write_text('IPC_VERSION = 4\n')
            with self.assertRaisesRegex(ValueError, 'ABI differs'):
                verify_abi(packaged, nightly)
            (nightly / client).write_text('IPC_VERSION = 4\n')
            verify_abi(packaged, nightly)
            (nightly / client).write_text('IPC_VERSION = 5\n')
            with self.assertRaisesRegex(ValueError, 'ABI differs'):
                verify_abi(packaged, nightly)
