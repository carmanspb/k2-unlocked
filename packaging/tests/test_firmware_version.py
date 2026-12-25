import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from firmware_version import bump, firmware_baseline, select_version, stable_history


class FirmwareVersionTests(unittest.TestCase):
    def test_only_tagged_formerly_published_drafts_count_as_stable_history(self):
        commit = 'a' * 40
        draft = dict(tag_name='v5.3.0', draft=True, target_commitish=commit, prerelease=False)
        self.assertFalse(stable_history(draft, self.fail))
        draft['published_at'] = '2026-12-24T22:11:33Z'
        self.assertTrue(stable_history(draft, lambda tag: commit))
        self.assertFalse(stable_history(dict(draft, prerelease=True), self.fail))
        with self.assertRaisesRegex(ValueError, 'differs from its tag'):
            stable_history(draft, lambda tag: 'b' * 40)

    def test_replacement_advances_past_withdrawn_stable_version(self):
        identity = dict(version='5.3.0', channel='stable', source_commit='a' * 40)
        before = dict(platform='2.0.2', packages={'camera': '3.2.0-r0'})
        candidate = dict(channel='stable', version_inputs=dict(before, platform='2.0.3'))
        result = select_version('5.3.0', '5.2.0', (identity, before), candidate, 'b' * 40, 'c' * 64)
        self.assertEqual(result['version'], '5.3.1')
        self.assertEqual(result['existing-version'], '')

    def test_highest_component_change(self):
        before = {'platform': '0.1.0-alpha.1', 'packages': {'a': '1.0.0_alpha1-r0', 'b': '1.0.0-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '0.1.0', 'packages': {'a': '1.0.1-r0', 'b': '1.2.0-r0'}}), (0, 2, 0))

    def test_channel_only(self):
        before = {'platform': '0.1.0-alpha.1', 'packages': {'a': '1.0.0_alpha1-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '0.1.0', 'packages': {'a': '1.0.0-r0'}}), (0, 1, 0))

    def test_packaging_revision(self):
        before = {'platform': '0.1.0', 'packages': {'a': '1.0.0-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '0.1.0', 'packages': {'a': '1.0.0-r1'}}), (0, 1, 1))

    def test_application_major_is_minor_but_removal_is_major(self):
        before = {'platform': '0.2.0-beta.5', 'packages': {'bridge': '0.1.1_beta2-r0'}}
        after = {'platform': '0.2.0-beta.6', 'packages': {'bridge': '1.0.0_beta1-r0'}}
        self.assertEqual(bump('1.1.0', before, after), (1, 2, 0))
        after['packages'].clear()
        self.assertEqual(bump('1.1.0', before, after), (2, 0, 0))

    def test_major(self):
        before = {'platform': '0.1.0', 'packages': {'a': '1.0.0-r0'}}
        self.assertEqual(bump('0.1.0', before, {'platform': '1.0.0', 'packages': {'a': '1.0.0-r0'}}), (1, 0, 0))


    def test_channel_promotion_can_reset_package_revision(self):
        before = {'platform': '0.2.0-alpha.2', 'packages': {'camera': '1.1.0_alpha2-r2'}}
        after = {'platform': '0.2.0-beta.1', 'packages': {'camera': '1.1.0_beta1-r0'}}
        self.assertEqual(bump('0.2.0', before, after), (0, 2, 0))

    def test_beta_uses_the_latest_alpha_to_count_new_features(self):
        source = 'a' * 40
        identity = {'version': '0.2.0-alpha.2', 'channel': 'alpha', 'source_commit': 'b' * 40}
        before = {'platform': '0.2.0-alpha.2', 'packages': {'camera': '1.0.1_alpha2-r0'}}
        beta = {'channel': 'beta', 'version_inputs': {'platform': '0.2.0-beta.1',
                                                     'packages': {'camera': '1.1.0_beta1-r0'}}}
        result = select_version('0.1.1', '0.1.0', (identity, before), beta, source, 'candidate')
        self.assertEqual(result, {'version': '0.3.0', 'previous-version': '0.2.0', 'existing-version': ''})
        beta['version_inputs']['packages']['camera'] = '1.0.1_beta1-r0'
        self.assertEqual(select_version('0.1.1', '0.1.0', (identity, before), beta, source, 'candidate')['version'],
                         '0.2.0')

    def test_retry_reuses_the_exact_full_firmware_version(self):
        candidate = {'channel': 'beta'}
        source = 'a' * 40
        identity = {'version': '0.3.0-beta.1', 'channel': 'beta', 'source_commit': source,
                    'candidate_sha256': 'exact-selection'}
        result = select_version('0.1.1', '0.1.0', (identity, {}), candidate, source, 'exact-selection')
        self.assertEqual(result, {'version': '0.3.0', 'previous-version': '0.3.0',
                                  'existing-version': '0.3.0-beta.1'})

    def test_initial_version_without_a_full_firmware_baseline(self):
        self.assertEqual(select_version('0.1.0', '', None, {}, 'a' * 40, ''),
                         {'version': '0.1.0', 'previous-version': '', 'existing-version': ''})

    def test_baseline_skips_incomplete_and_unreachable_releases(self):
        repository = 'carmanspb/k2-unlocked'
        source = 'a' * 40
        stable = 'b' * 40
        alpha = 'c' * 40
        beta = 'd' * 40

        def release(tag, commit, channel, complete=True):
            firmware = f'k2-unlocked-{tag}.zip'
            identity = {'repository': repository, 'tag': tag, 'version': tag[1:], 'channel': channel,
                        'source_commit': commit}
            assets = [{'name': name} for name in (firmware, firmware + '.sha256', 'assembly-inputs.json')]
            assets.append({'name': 'release-identity.json', 'data': identity})
            if complete:
                assets.append({'name': 'apk-feed-manifest.json',
                               'data': {'platform_version': '0.2.0', 'packages': {}}})
            return json.dumps({'tag_name': tag, 'draft': channel != 'stable',
                               'prerelease': channel != 'stable', 'assets': assets})

        releases = '\n'.join([
            release('v0.2.0-alpha.2', alpha, 'alpha'),
            release('v0.3.0-beta.2', beta, 'beta', complete=False),
            release('v0.2.0-beta.1', beta, 'beta'),
            release('v0.1.0', stable, 'stable'),
        ])
        with patch('firmware_version.subprocess.check_output', return_value=releases), \
                patch('firmware_version.read_release_json', side_effect=lambda _, asset: asset['data']), \
                patch('firmware_version.subprocess.run', side_effect=[
                    subprocess.CompletedProcess([], 1), subprocess.CompletedProcess([], 0),
                ]):
            identity, before = firmware_baseline(repository, source)
        self.assertEqual(identity['tag'], 'v0.2.0-alpha.2')
        self.assertEqual(before, {'platform': '0.2.0', 'packages': {}})
