"""Reject invalid candidate proposals before producing integration files."""

import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import textwrap
import unittest

from git_fixture_env import isolate_git_fixture
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import propose_release_candidate as proposal


class ProposalTests(unittest.TestCase):
    def setUp(self):
        self.registry = {'schema_version': 1, 'signing_key_sha256': 'f' * 64,
                         'channels': {'1': {'release_tag': 'platform-1.0.0-feed-2', 'sha256': 'd' * 64}},
                         'prerelease_channels': {'beta': {'1': {'release_tag': 'platform-1.0.0-feed-2', 'sha256': 'b' * 64}}}}
        self.candidate = {'schema_version': 1, 'channel': 'beta', 'version': '2.0.0-beta.1',
                          'full_firmware': True, 'platform': {'version': '1.1.0-beta.1'},
                          'feed': {'release_tag': 'platform-1.1.0-beta.1-feed-3', 'bundle_sha256': 'a' * 64}}

    def test_platform_scoped_feed_archives_old_url_and_updates_only_its_platform(self):
        self.candidate['feed']['repository_scope'] = 'platform'
        original = copy.deepcopy(self.registry)
        result = proposal.proposed_registry(self.candidate, self.registry)
        self.assertEqual(self.registry, original)
        archived = result['prerelease_archives']['beta']
        self.assertEqual(archived['v1'], self.registry['prerelease_channels']['beta']['1'])
        self.assertEqual(result['prerelease_channels']['beta']['1']['repository_scope'], 'platform')
        next_candidate = copy.deepcopy(self.candidate)
        next_candidate['platform']['version'] = '1.2.0-beta.1'
        next_candidate['feed']['release_tag'] = 'platform-1.2.0-beta.1-feed-4'
        next_result = proposal.proposed_registry(next_candidate, result)
        self.assertEqual(next_result['prerelease_archives']['beta']['v1.1.0-beta.1'],
                         result['prerelease_channels']['beta']['1'])
        self.assertIn('v1', next_result['prerelease_archives']['beta'])
        next_candidate['feed']['release_tag'] = 'platform-1.2.0-beta.1-feed-5'
        same_platform = proposal.proposed_registry(next_candidate, next_result)
        self.assertEqual(same_platform['prerelease_archives'], next_result['prerelease_archives'])
        next_candidate['platform']['version'] = '1.1.0-beta.1'
        next_candidate['feed']['release_tag'] = 'platform-1.1.0-beta.1-feed-6'
        with self.assertRaisesRegex(ValueError, 'frozen testing Platform'):
            proposal.proposed_registry(next_candidate, same_platform)
        next_candidate['platform']['version'] = '1.2.0-beta.1'
        next_candidate['feed']['release_tag'] = 'platform-1.2.0-beta.1-feed-6'
        next_candidate['feed'].pop('repository_scope')
        with self.assertRaisesRegex(ValueError, 'shared major URL'):
            proposal.proposed_registry(next_candidate, same_platform)


    def test_five_path_retention_keeps_current_bridge_and_newest_distinct_archives(self):
        for channel in ('alpha', 'beta'):
            with self.subTest(channel=channel):
                registry = copy.deepcopy(self.registry)
                def entry(version, number, **extra):
                    return {'release_tag': f'platform-{version}-feed-{number}',
                            'sha256': 'b' * 64, 'repository_scope': 'platform', **extra}
                initial = f'2.1.0-{channel}.10'
                bridge = f'2.0.0-{channel}.1'
                older = f'2.1.0-{channel}.2'
                latest = f'2.10.0-{channel}.1'
                registry['prerelease_channels'][channel] = {
                    '1': entry(f'1.0.0-{channel}.1', 1),
                    '2': entry(initial, 10),
                }
                registry['prerelease_archives'] = {channel: {
                    'v' + older: entry(older, 9),
                    'v' + bridge: entry(bridge, 2, retain_for_migration=True),
                    'v' + f'2.0.1-{channel}.1': entry(f'2.0.1-{channel}.1', 3),
                    'v' + f'2.1.0-{channel}.9': entry(f'2.1.0-{channel}.9', 8),
                }}
                candidate = {**self.candidate, 'channel': channel,
                             'version': f'5.0.0-{channel}.1',
                             'platform': {'version': latest},
                             'feed': {'release_tag': f'platform-{latest}-feed-11',
                                      'bundle_sha256': 'a' * 64, 'repository_scope': 'platform'}}
                original = copy.deepcopy(registry)
                result = proposal.proposed_registry(candidate, registry)
                self.assertEqual(registry, original)
                paths = proposal.apk_feed.publication_entries(result, channel)
                self.assertEqual(set(paths), {'v' + f'1.0.0-{channel}.1', 'v' + latest,
                                             'v' + bridge, 'v' + initial, 'v' + f'2.1.0-{channel}.9'})
                self.assertEqual(paths['v' + bridge], registry['prerelease_archives'][channel]['v' + bridge])
                self.assertEqual(result['channels'], registry['channels'])
                other = 'beta' if channel == 'alpha' else 'alpha'
                self.assertEqual(proposal.apk_feed.publication_entries(result, other),
                                 proposal.apk_feed.publication_entries(registry, other))

    def test_migration_marker_survives_refresh_and_displacement(self):
        self.candidate['feed']['repository_scope'] = 'platform'
        result = proposal.proposed_registry(self.candidate, self.registry)
        current = result['prerelease_channels']['beta']['1']
        current['retain_for_migration'] = True
        self.candidate['feed']['release_tag'] = 'platform-1.1.0-beta.1-feed-4'
        refreshed = proposal.proposed_registry(self.candidate, result)
        self.assertTrue(refreshed['prerelease_channels']['beta']['1']['retain_for_migration'])
        self.candidate['platform']['version'] = '1.2.0-beta.1'
        self.candidate['feed']['release_tag'] = 'platform-1.2.0-beta.1-feed-5'
        displaced = proposal.proposed_registry(self.candidate, refreshed)
        self.assertTrue(displaced['prerelease_archives']['beta']['v1.1.0-beta.1']['retain_for_migration'])
        self.assertNotIn('retain_for_migration', displaced['prerelease_channels']['beta']['1'])

    def test_candidate_only_pages_validation_does_not_stage_archived_drafts(self):
        self.candidate['feed']['repository_scope'] = 'platform'
        self.registry['signing_key_sha256'] = proposal.apk_feed.digest(proposal.apk_feed.PUBLIC_KEY)
        publication = proposal.proposed_registry(self.candidate, self.registry)
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/pages.yml').read_text()
        start = 'python3 -B - "$RUNNER_TEMP/base-apk-feeds.json" "$registry" <<' + "'PYCODE'" + '\n'
        snippet = textwrap.dedent(workflow.split(start, 1)[1].split('\n          PYCODE', 1)[0])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'config').mkdir()
            (root / 'config/release-candidate.json').write_text(json.dumps(self.candidate))
            current = root / 'config/apk-feeds.json'
            current.write_text(json.dumps(publication))
            base = root / 'base.json'
            base.write_text(json.dumps(self.registry))
            filtered = root / 'candidate.json'
            original_cwd = Path.cwd()
            try:
                os.chdir(root)
                with patch.object(proposal.apk_feed, 'REGISTRY', current), \
                        patch.object(sys, 'argv', ['workflow', str(base), str(filtered)]):
                    exec(compile(snippet, 'pages.yml', 'exec'), {})
            finally:
                os.chdir(original_cwd)
            result = proposal.apk_feed.load_registry(filtered)
            entries = proposal.apk_feed.publication_entries(result, 'beta')
            self.assertEqual(set(entries), {'v1.1.0-beta.1'})
            self.assertEqual(result['prerelease_archives'], {})
            self.assertIn('v1', json.loads(current.read_text())['prerelease_archives']['beta'])

    def test_proposes_new_snapshot_without_mutating_registry(self):
        original = copy.deepcopy(self.registry)
        result = proposal.proposed_registry(self.candidate, self.registry)
        self.assertEqual(self.registry, original)
        self.assertEqual(result['prerelease_channels']['beta']['1']['sha256'], 'a' * 64)
        self.assertEqual(result['signing_key_sha256'], original['signing_key_sha256'])
        self.assertEqual(result['channels'], original['channels'])

    def test_updates_only_selected_channel_and_retains_exact_source(self):
        registry = copy.deepcopy(self.registry)
        registry['prerelease_channels']['alpha'] = {'1': {'release_tag': 'platform-1.0.0-alpha.1-feed-1', 'sha256': 'c' * 64}}
        self.candidate['feed']['source'] = {'run_id': 8, 'repository': 'carmanspb/k2-unlocked-package-feed'}
        self.candidate['platform']['source'] = {'run_id': 9}
        result = proposal.proposed_registry(self.candidate, registry)
        self.assertEqual(result['channels'], registry['channels'])
        self.assertEqual(result['prerelease_channels']['alpha'], registry['prerelease_channels']['alpha'])
        entry = result['prerelease_channels']['beta']['1']
        self.assertEqual(entry['source'], self.candidate['feed']['source'])
        self.assertEqual(entry['platform'], self.candidate['platform'])

    def test_rejects_rollback_or_changed_bytes_at_existing_snapshot_number(self):
        for tag in ['platform-1.0.0-feed-1', 'platform-1.0.0-feed-2']:
            self.candidate['platform']['version'] = '1.0.0'
            self.candidate['feed']['release_tag'] = tag
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, 'advance the approved'):
                proposal.proposed_registry(self.candidate, self.registry)

    def test_rejects_feed_tag_for_different_platform(self):
        self.candidate['platform']['version'] = '1.2.0'
        with self.assertRaisesRegex(ValueError, 'differs from selected Platform'):
            proposal.proposed_registry(self.candidate, self.registry)

    def test_signature_failure_leaves_no_integration_files(self):
        inputs = {'artifacts': {'platform': {'sha256': 'c' * 64}}}
        manifest = {'candidate_channel': 'beta', 'packages': dict.fromkeys(proposal.apk_feed.EXPECTED_PACKAGES, {'version': '1.0.0-r0'}),
                    'platform_version': '1.1.0-beta.1', 'platform_rootfs_sha256': 'c' * 64}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'proposal'
            with patch.object(proposal.apk_feed, 'load_registry', return_value=self.registry), \
                    patch.object(proposal, 'prepare', return_value=inputs), \
                    patch.object(proposal.apk_feed, 'unpack', return_value=manifest), \
                    patch.object(proposal.apk_feed, 'verify_signatures', side_effect=ValueError('invalid signature')), \
                    self.assertRaisesRegex(ValueError, 'invalid signature'):
                proposal.verify_proposal(self.candidate, Path('registry'), output, 'd' * 40, None)
            self.assertFalse(output.exists())

    def test_verified_files_keep_exact_selection_and_develop_base(self):
        inputs = {'artifacts': {'platform': {'sha256': 'c' * 64}}}
        manifest = {'candidate_channel': 'beta', 'packages': dict.fromkeys(proposal.apk_feed.EXPECTED_PACKAGES, {'version': '1.0.0-r0'}),
                    'platform_version': '1.1.0-beta.1', 'platform_rootfs_sha256': 'c' * 64}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'proposal'
            with patch.object(proposal.apk_feed, 'load_registry', return_value=self.registry), \
                    patch.object(proposal, 'prepare', side_effect=lambda candidate, destination, output, transport, **kwargs: (destination.mkdir(), (destination / 'fixture').write_bytes(b'input'), inputs)[-1]), \
                    patch.object(proposal.apk_feed, 'unpack', return_value=manifest), \
                    patch.object(proposal.apk_feed, 'verify_signatures') as verify:
                proposal.verify_proposal(self.candidate, Path('registry'), output, 'd' * 40, None)
            verify.assert_called_once()
            self.assertEqual(json.loads((output / 'release-candidate.json').read_text()),
                             {**self.candidate, 'version_inputs': proposal.snapshot(manifest)})
            self.assertEqual(json.loads((output / 'verification.json').read_text())['base_commit'], 'd' * 40)


    def test_restored_request_compares_original_selection_without_mutating_checkpoint(self):
        restored = {**self.candidate, 'prepared_inputs': {'artifact_id': 123},
                    'version_inputs': {'platform': '1.1.0-beta.1', 'packages': {}}}
        before = copy.deepcopy(restored)
        proposal.verify_restored_request(restored, self.candidate)
        self.assertEqual(restored, before)
        changed = {**self.candidate, 'feed': {**self.candidate['feed'], 'bundle_sha256': 'b' * 64}}
        with self.assertRaisesRegex(ValueError, 'differs from the complete requested selection'):
            proposal.verify_restored_request(restored, changed)
        with self.assertRaisesRegex(ValueError, 'differs from the complete requested selection'):
            proposal.verify_restored_request(restored, {**self.candidate, 'version_inputs': restored['version_inputs']})

    def test_same_pending_selection_is_reused_and_different_one_is_rejected(self):
        import base64
        pull = {'number': 100, 'head': {'repo': {'full_name': 'carmanspb/k2-unlocked'},
                                      'ref': 'repo/release-candidate-123-1'}}
        for selection, expected in [(self.candidate, True), ({**self.candidate, 'version': '2.0.0-beta.2'}, False)]:
            content = {'content': base64.b64encode(json.dumps(selection).encode()).decode()}
            with self.subTest(expected=expected), patch.object(proposal, 'command', side_effect=[
                    json.dumps(pull), json.dumps(content)]):
                if expected:
                    self.assertEqual(proposal.pending_proposal(self.candidate),
                                     'https://github.com/carmanspb/k2-unlocked/pull/100')
                else:
                    with self.assertRaisesRegex(ValueError, 'different release candidate'):
                        proposal.pending_proposal(self.candidate)

    def test_develop_advance_rejects_publish_before_any_git_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'release-candidate.json').write_text(json.dumps(self.candidate))
            (root / 'verification.json').write_text(json.dumps({'base_commit': 'c' * 40}))
            with patch.object(proposal, 'pending_proposal', return_value=None), \
                    patch.object(proposal, 'command', return_value='d' * 40) as command, \
                    self.assertRaisesRegex(ValueError, 'Develop advanced'):
                proposal.publish_proposal(root, root, 'repo/release-candidate-123-1')
            self.assertEqual(command.call_count, 1)
            self.assertEqual(command.call_args.args[-2:], ('rev-parse', 'HEAD'))

    def test_channel_and_rootfs_mismatch_leave_no_integration_files(self):
        inputs = {'artifacts': {'platform': {'sha256': 'c' * 64}}}
        for channel, rootfs in [('alpha', 'c' * 64), ('beta', 'e' * 64)]:
            manifest = {'candidate_channel': channel, 'packages': dict.fromkeys(proposal.apk_feed.EXPECTED_PACKAGES, {'version': '1.0.0-r0'}),
                        'platform_rootfs_sha256': rootfs}
            with self.subTest(channel=channel, rootfs=rootfs), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'proposal'
                with patch.object(proposal.apk_feed, 'load_registry', return_value=self.registry), \
                        patch.object(proposal, 'prepare', return_value=inputs), \
                        patch.object(proposal.apk_feed, 'unpack', return_value=manifest), \
                        patch.object(proposal.apk_feed, 'verify_signatures') as verify, self.assertRaises(ValueError):
                    proposal.verify_proposal(self.candidate, Path('registry'), output, 'd' * 40, None)
                verify.assert_not_called()
                self.assertFalse(output.exists())

    def test_publish_pushes_only_integration_branch_and_reviewed_files(self):
        isolate_git_fixture(self)
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkout, verified, remote = (root / name for name in ('checkout', 'verified', 'remote.git'))
            checkout.mkdir()
            verified.mkdir()
            def git(*args):
                return subprocess.check_output(['git', '-C', str(checkout), *args], text=True).strip()
            git('init', '-q', '-b', 'develop')
            git('config', 'user.name', 'CI fixture')
            git('config', 'user.email', 'fixture@example.invalid')
            (checkout / 'config').mkdir()
            (checkout / 'config/apk-feeds.json').write_text(json.dumps(self.registry))
            git('add', 'config/apk-feeds.json')
            git('commit', '-q', '-m', 'baseline')
            baseline = git('rev-parse', 'HEAD')
            subprocess.check_call(['git', 'init', '-q', '--bare', str(remote)])
            git('remote', 'add', 'origin', str(remote))
            git('push', '-q', 'origin', 'develop')
            (verified / 'apk-feeds.json').write_text(json.dumps(proposal.proposed_registry(self.candidate, self.registry)))
            (verified / 'release-candidate.json').write_text(json.dumps(self.candidate))
            (verified / 'verification.json').write_text(json.dumps({'base_commit': baseline}))
            original = proposal.command
            def command(*args):
                return 'https://github.com/carmanspb/k2-unlocked/pull/100' if args[0] == 'gh' else original(*args)
            with patch.object(proposal, 'pending_proposal', return_value=None), \
                    patch.object(proposal, 'command', side_effect=command):
                url = proposal.publish_proposal(verified, checkout, 'repo/release-candidate-123-1')
            self.assertTrue(url.endswith('/100'))
            self.assertEqual(git('rev-parse', 'origin/develop'), baseline)
            self.assertEqual(git('branch', '--show-current'), 'repo/release-candidate-123-1')
            self.assertEqual(set(git('diff', '--name-only', baseline, 'HEAD').splitlines()),
                             {'config/apk-feeds.json', 'config/release-candidate.json'})

    def test_archived_major_is_preserved_and_cannot_receive_new_updates(self):
        registry = copy.deepcopy(self.registry)
        registry['prerelease_channels']['beta']['2'] = {'release_tag': 'platform-2.0.0-feed-1', 'sha256': 'c' * 64}
        with self.assertRaisesRegex(ValueError, 'newest Platform major'):
            proposal.proposed_registry(self.candidate, registry)
        self.candidate['platform']['version'] = '3.0.0'
        self.candidate['feed']['release_tag'] = 'platform-3.0.0-feed-1'
        result = proposal.proposed_registry(self.candidate, registry)
        self.assertEqual(result['prerelease_channels']['beta']['1'], registry['prerelease_channels']['beta']['1'])
        self.assertEqual(result['prerelease_channels']['beta']['2'], registry['prerelease_channels']['beta']['2'])

    def test_completed_request_cannot_open_a_stale_integration_proposal(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'proposal'
            with patch.object(proposal, 'request_active', return_value=False), \
                    patch.object(proposal, 'prepare') as retrieve, self.assertRaisesRegex(ValueError, 'complete or cancelled'):
                proposal.verify_proposal(self.candidate, Path('registry'), output, 'd' * 40, None)
            retrieve.assert_not_called()
            self.assertFalse(output.exists())


    def test_cancelled_restored_request_cannot_open_or_reuse_an_integration_pr(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'release-candidate.json').write_text(json.dumps(self.candidate))
            with patch.object(proposal, 'request_active', return_value=False), \
                    patch.object(proposal, 'pending_proposal') as pending, \
                    patch.object(proposal, 'command') as command, self.assertRaisesRegex(ValueError, 'complete or cancelled'):
                proposal.publish_proposal(root, root, 'repo/release-candidate-123-1')
            pending.assert_not_called()
            command.assert_not_called()
