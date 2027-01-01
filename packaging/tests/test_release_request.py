"""Check release selection, immutable baselines, and exact request ownership."""

import copy
import json
import tempfile
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_request as coordinator

FLUIDD = 'k2-unlocked-fluidd'
SERVICES = 'k2-unlocked-platform-services'
PROJECTS = {FLUIDD: {'repository': 'carmanspb/' + FLUIDD, 'package': FLUIDD},
            SERVICES: {'repository': 'carmanspb/' + SERVICES, 'services': ['k2-system', 'k2-network']}}


def options(**changes):
    return {'channel': 'alpha', 'approved-platform-major': '',
            **dict.fromkeys({'release-all-components', 'platform', 'full-firmware', 'force-rebuild', *coordinator.OPTIONS}, False),
            **changes}


def manifest():
    return {'schema_version': 1, 'platform_version': '1.0.0', 'platform_release': 'v1.0.0',
            'platform_rootfs_sha256': 'f' * 64,
            'component_releases': {FLUIDD: 'v1.2.3', SERVICES: 'v2.0.0'},
            'packages': {name: {'source_commit': 'a' * 40, 'inputs': {'version': version, 'source_sha256': 'b' * 64}}
                         for name, version in [(FLUIDD, '1.2.3'), ('k2-system', '2.0.0'), ('k2-network', '1.0.0')]}}


class ReleaseRequestTests(unittest.TestCase):
    def test_withdrawn_firmware_requires_matching_tag_and_receipts(self):
        commit = 'a' * 40
        identity = dict(repository=coordinator.REPOSITORY, tag='v5.3.0', version='5.3.0',
                        source_commit=commit, channel='stable')
        release = dict(id=1, tag_name='v5.3.0', prerelease=False, draft=True, published_at='2026-12-24T22:11:33Z',
                       target_commitish=commit, assets=[])
        with tempfile.TemporaryDirectory() as directory:
            for name, value in [('release-identity.json', identity), ('assembly-inputs.json', {})]:
                path = Path(directory) / name
                path.write_text(json.dumps(value))
                release['assets'].append(dict(name=name, url=str(path), digest='sha256:' + coordinator.apk_feed.digest(path)))

            def download(args, stdout, **kwargs):
                stdout.write(Path(args[-1]).read_bytes())

            with patch.dict(coordinator.os.environ, ROOT_TOKEN='test'), patch.object(
                    coordinator.subprocess, 'check_output', return_value=json.dumps(release)), patch.object(
                    coordinator.subprocess, 'run', side_effect=download), patch.object(
                    coordinator, 'api', return_value={'object': {'sha': commit}}):
                self.assertEqual(coordinator.previous_firmware('stable')['identity'], identity)
                self.assertIsNone(coordinator.previous_firmware('beta'))

    def test_published_testing_firmware_is_a_verified_baseline(self):
        for channel in ('alpha', 'beta'):
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as directory:
                commit = 'a' * 40
                version = f'5.7.0-{channel}.1'
                identity = dict(repository=coordinator.REPOSITORY, tag='v' + version, version=version,
                                source_commit=commit, channel=channel)
                release = dict(id=1, tag_name=identity['tag'], prerelease=True, draft=False,
                               target_commitish=commit, assets=[])
                for name, value in [('release-identity.json', identity), ('assembly-inputs.json', {})]:
                    path = Path(directory) / name
                    path.write_text(json.dumps(value))
                    release['assets'].append(dict(name=name, url=str(path),
                                                  digest='sha256:' + coordinator.apk_feed.digest(path)))

                def download(args, stdout, **kwargs):
                    stdout.write(Path(args[-1]).read_bytes())

                with patch.dict(coordinator.os.environ, ROOT_TOKEN='test'), patch.object(
                        coordinator.subprocess, 'check_output', return_value=json.dumps(release)), patch.object(
                        coordinator.subprocess, 'run', side_effect=download), patch.object(
                        coordinator, 'api', return_value={'object': {'sha': commit}}) as api:
                    self.assertEqual(coordinator.previous_firmware(channel)['identity'], identity)
                    api.assert_called_once_with(coordinator.REPOSITORY, 'git/ref/tags/' + identity['tag'], root=True)
                    self.assertIsNone(coordinator.previous_firmware('stable'))
                    self.assertIsNone(coordinator.previous_firmware('alpha' if channel == 'beta' else 'beta'))
                    api.return_value = {'object': {'sha': 'b' * 40}}
                    with self.assertRaisesRegex(ValueError, 'Published testing firmware receipt differs from its tag'):
                        coordinator.previous_firmware(channel)
                    release['draft'] = True
                    with patch.object(coordinator.subprocess, 'check_output', return_value=json.dumps(release)):
                        self.assertEqual(coordinator.previous_firmware(channel)['identity'], identity)

    def test_prior_requirements_follow_the_model_package(self):
        repo = 'k2-unlocked-print-watch'
        package = coordinator.apk_feed.FAILED_PRINT_MODEL
        rows = [{'consumer': repo}, {'consumer': repo + '/' + package}]
        manifest = {'candidate_sources': {'requires': rows}}
        project = {'repository': 'carmanspb/' + repo, 'package': package}
        self.assertEqual(coordinator.prior_requirements(manifest, repo + '-failed-print', project), rows[1:])
        project['package'] = coordinator.apk_feed.BED_DEBRIS_MODEL
        self.assertEqual(coordinator.prior_requirements(manifest, repo, project), rows[:1])

    def test_print_watch_models_are_independently_selectable(self):
        name = 'k2-unlocked-print-watch'
        repository = 'carmanspb/' + name
        failed = name + '-failed-print'
        projects = {name: {'repository': repository},
                    failed: {'repository': repository, 'model': 'failed-print'}}
        for selected in ([name], [failed], [name, failed]):
            choices = {key.removeprefix('k2-unlocked-'): True for key in selected}
            plan = coordinator.make_plan(options(**choices), projects, 123, 'a' * 40)
            self.assertEqual(plan['components'], selected)
            self.assertEqual([coordinator.receipt_key(projects[key]) for key in selected],
                             ['carmanspb/' + key for key in selected])

    def test_hardware_bus_is_independently_selectable_and_legacy_inputs_work(self):
        name = 'k2-unlocked-hardware-bus'
        projects = {**PROJECTS, name: {'repository': 'carmanspb/' + name}}
        choice = coordinator.make_plan(options(**{'hardware-bus': True}), projects, 123, 'a' * 40)
        self.assertEqual(choice['components'], [name])
        legacy = options(fluidd=True)
        del legacy['hardware-bus']
        self.assertEqual(coordinator.make_plan(legacy, projects, 123, 'a' * 40)['components'], [FLUIDD])

    def test_selects_any_combination_and_all_components(self):
        selected = coordinator.make_plan(options(fluidd=True), PROJECTS, 123, 'a' * 40)
        self.assertEqual(selected['components'], [FLUIDD])
        all_components = coordinator.make_plan(options(**{'release-all-components': True}), PROJECTS, 123, 'a' * 40)
        self.assertEqual(set(all_components['components']), set(PROJECTS))

    def test_omitted_optional_major_matches_explicit_empty_major(self):
        explicit = options(**{'platform-services': True})
        omitted = dict(explicit)
        del omitted['approved-platform-major']
        self.assertEqual(coordinator.make_plan(omitted, PROJECTS, 123, 'a' * 40),
                         coordinator.make_plan(explicit, PROJECTS, 123, 'a' * 40))

    def test_missing_required_selection_and_unknown_options_still_fail(self):
        missing = options(fluidd=True)
        del missing['force-rebuild']
        for invalid in (missing, options(fluidd=True, unexpected=True)):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, 'Unknown or missing'):
                coordinator.make_plan(invalid, PROJECTS, 123, 'a' * 40)

    def test_post_wait_jobs_use_explicit_success_gates(self):
        # Once one bounded wait succeeds, the later waits are intentionally skipped.
        workflow = (Path(__file__).resolve().parents[2] /
                    '.github/workflows/prepare-selected-release.yml').read_text()
        for job, following, prerequisites in (
            ('collect', 'finish-noop', ('initialize', 'start', 'ready')),
            ('finish-noop', 'handoff', ('initialize', 'collect')),
            ('handoff', None, ('initialize', 'collect')),
        ):
            block = workflow.split(f'\n  {job}:\n', 1)[1]
            if following:
                block = block.split(f'\n  {following}:\n', 1)[0]
            condition = next((line for line in block.splitlines()
                              if line.startswith('    if:')), '')
            with self.subTest(job=job):
                self.assertIn('!cancelled()', condition)
                for prerequisite in prerequisites:
                    self.assertIn(f"needs.{prerequisite}.result == 'success'", condition)

    def test_full_firmware_checks_all_components_by_default(self):
        selected = coordinator.make_plan(options(**{'full-firmware': True}), PROJECTS, 123, 'a' * 40)
        self.assertEqual(set(selected['components']), set(PROJECTS))
        self.assertTrue(selected['full_firmware'])
        self.assertFalse(selected['platform'])
        with_platform = coordinator.make_plan(options(platform=True, **{'full-firmware': True}), PROJECTS, 123, 'a' * 40)
        self.assertEqual(set(with_platform['components']), set(PROJECTS))
        self.assertTrue(with_platform['platform'])
        specific = coordinator.make_plan(options(fluidd=True, **{'full-firmware': True}), PROJECTS, 123, 'a' * 40)
        self.assertEqual(specific['components'], [FLUIDD])

    def test_rejects_empty_or_unconfigured_selection_and_implicit_major(self):
        for value in [options(), options(camera=True), options(fluidd=True, **{'approved-platform-major': '2.0.0'})]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                coordinator.make_plan(value, PROJECTS, 123, 'a' * 40)

    def test_request_reference_is_idempotent_and_cannot_take_over_another_request(self):
        plan = coordinator.make_plan(options(fluidd=True), PROJECTS, 123, 'a' * 40)
        responses = []
        def request(repo, endpoint, payload=None, **kwargs):
            responses.append((endpoint, payload))
            return [] if payload is None else {}
        coordinator.acquire_request(plan, request)
        self.assertEqual(responses[-1], ('git/refs', {'ref': 'refs/heads/repo/release-request-123', 'sha': 'a' * 40}))
        with self.assertRaisesRegex(ValueError, 'still active'):
            coordinator.acquire_request(plan, lambda *args, **kwargs: [{'ref': 'refs/heads/repo/release-request-456', 'object': {'sha': 'a' * 40}}])

    def test_legacy_baselines_are_exact_release_tags(self):
        result = coordinator.baseline_components(manifest(), PROJECTS)
        self.assertEqual(result[FLUIDD], {'release_tag': 'v1.2.3'})
        self.assertEqual(result[SERVICES], {'release_tag': 'v2.0.0'})

    def test_draft_baselines_preserve_exact_prepared_artifact_descriptors(self):
        previous = manifest()
        source = {'repository': 'carmanspb/' + FLUIDD, 'run_id': 123, 'artifact_id': 456, 'sha256': 'c' * 64}
        previous['candidate_sources'] = {'packages': {FLUIDD: {'candidate_source': source}}}
        result = coordinator.baseline_components(previous, PROJECTS)
        self.assertEqual(result[FLUIDD], {**source, 'fallback_release_tag': 'v1.2.3'})
        self.assertEqual(result[SERVICES], {'release_tag': 'v2.0.0'})

    def test_root_relay_uses_original_feed_origin_for_durable_fallback(self):
        registry = {'channels': {'1': {'release_tag': 'platform-1.0.0-feed-3', 'sha256': 'a' * 64}}}
        origin = {'repository': 'carmanspb/k2-unlocked-package-feed', 'source_commit': 'b' * 40}
        candidate = {'feed': {'release_tag': 'platform-1.0.0-feed-3', 'bundle_sha256': 'a' * 64,
                             'source': {'repository': coordinator.REPOSITORY}, 'origin_source': origin}}
        self.assertEqual(coordinator.baseline_previous(registry, candidate, '1')['source'], origin)
        del candidate['feed']['origin_source']
        self.assertNotIn('source', coordinator.baseline_previous(registry, candidate, '1'))

    def test_history_preserves_independent_versions_and_legacy_prerelease_source(self):
        previous = manifest()
        previous['packages'][FLUIDD]['inputs']['version'] = '1.2.3_alpha2'
        result = coordinator.history(previous)
        self.assertEqual(result[FLUIDD][0]['version'], '1.2.3-alpha.2')
        self.assertEqual(result['k2-network'][0]['version'], '1.0.0')
        previous['candidate_sources'] = {'history': result, 'packages': {FLUIDD: {'version': '1.2.3-alpha.2', 'source_commit': 'a' * 40}}}
        self.assertEqual(coordinator.history(previous), result)

    def select(self, plan, projects, platform=None, prior=None, diff=1):
        previous = {'release_tag': 'platform-1.0.0-feed-3', 'sha256': 'c' * 64}
        with patch.object(coordinator.subprocess, 'run', return_value=subprocess.CompletedProcess([], diff)):
            return coordinator.select(plan, manifest(), {'version': '1.0.0', 'release_tag': 'v1.0.0'},
                projects, platform, prior, Path('checkout'), previous, ['platform-0.1.0-feed-8'],
                version_to_apk=lambda value: value.removeprefix('v'),
                next_tag=lambda version, tags: f'platform-{version}-feed-4')

    def test_unchanged_component_selection_is_noop_even_with_new_collection_source(self):
        plan = coordinator.make_plan(options(fluidd=True), PROJECTS, 123, 'a' * 40)
        projects = copy.deepcopy(PROJECTS)
        projects[FLUIDD]['prepared'] = {'source': {'source_commit': 'd' * 40},
            'release_required': False, 'packages': {FLUIDD: {'version': '1.2.3', 'sha256': 'b' * 64}}}
        self.assertTrue(self.select(plan, projects)['no_op'])

    def test_changed_component_keeps_every_other_component_at_approved_versions(self):
        plan = coordinator.make_plan(options(fluidd=True), PROJECTS, 123, 'a' * 40)
        projects = copy.deepcopy(PROJECTS)
        projects[FLUIDD]['prepared'] = {'source': {'run_id': 321}, 'release_required': True,
                                      'packages': {FLUIDD: {'version': '1.2.4', 'sha256': 'b' * 64}}}
        result = self.select(plan, projects)
        self.assertTrue(result['new_feed'])
        self.assertEqual(result['components'][FLUIDD], {'run_id': 321})
        self.assertEqual(result['components'][SERVICES], {'release_tag': 'v2.0.0'})
        self.assertFalse(result['orchestration']['full_firmware'])

    def test_new_platform_major_uses_old_package_baseline_without_updating_old_channel(self):
        plan = coordinator.make_plan(options(platform=True, **{'approved-platform-major': '2.0.0'}), PROJECTS, 123, 'a' * 40)
        result = self.select(plan, PROJECTS, {'version': '2.0.0', 'source': {'run_id': 321},
                                            'rootfs_sha256': 'd' * 64, 'release_required': True})
        self.assertEqual(result['platform']['version'], '2.0.0')
        self.assertEqual(result['previous_feed']['release_tag'], 'platform-1.0.0-feed-3')
        self.assertEqual(result['components'], coordinator.baseline_components(manifest(), PROJECTS))

    def unchanged_components(self):
        projects = copy.deepcopy(PROJECTS)
        for name, packages in [(FLUIDD, {FLUIDD: '1.2.3'}), (SERVICES, {'k2-system': '2.0.0', 'k2-network': '1.0.0'})]:
            projects[name]['prepared'] = {'source': {'run_id': 321}, 'release_required': False,
                                          'packages': {package: {'version': version, 'sha256': 'b' * 64}
                                                       for package, version in packages.items()}}
        return projects

    def test_full_only_release_reuses_signed_feed_and_creates_no_component_releases(self):
        plan = coordinator.make_plan(options(**{'full-firmware': True}), PROJECTS, 123, 'a' * 40)
        result = self.select(plan, self.unchanged_components())
        self.assertFalse(result['new_feed'])
        self.assertTrue(result['orchestration']['full_firmware'])
        self.assertEqual(result['orchestration']['release_projects'], [])
        self.assertEqual(result['orchestration']['feed_release_tag'], 'platform-1.0.0-feed-3')

    def test_same_full_firmware_inputs_are_noop_after_finalized_release(self):
        plan = coordinator.make_plan(options(**{'full-firmware': True}), PROJECTS, 123, 'a' * 40)
        prior = {'identity': {'channel': 'alpha', 'source_commit': 'd' * 40},
                 'inputs': {'artifacts': {'apk-feed': {'sha256': 'c' * 64}}}}
        self.assertTrue(self.select(plan, self.unchanged_components(), prior=prior, diff=0)['no_op'])
        self.assertFalse(self.select(plan, self.unchanged_components(), prior=prior, diff=1).get('no_op', False))

    def test_dependency_only_change_updates_feed_without_releasing_unchanged_payload(self):
        plan = coordinator.make_plan(options(fluidd=True), PROJECTS, 123, 'a' * 40)
        projects = copy.deepcopy(PROJECTS)
        projects[FLUIDD]['prepared'] = {'source': {'run_id': 321}, 'release_required': False,
            'requires': [{'consumer': FLUIDD, 'provider': SERVICES + '/k2-system', 'pull_request': 7}],
            'packages': {FLUIDD: {'version': '1.2.3', 'sha256': 'b' * 64}}}
        result = self.select(plan, projects)
        self.assertTrue(result['new_feed'])
        self.assertEqual(result['components'][FLUIDD], {'run_id': 321})
        self.assertFalse(projects[FLUIDD]['prepared']['release_required'])


class BaselineAndRelayTests(unittest.TestCase):
    def test_stable_uses_main_config_while_alpha_and_beta_use_develop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for branch in ['main', 'develop']:
                path = root / branch / 'config'
                path.mkdir(parents=True)
                (path / 'release-candidate.json').write_text(json.dumps({'branch': branch}))
            with patch.object(coordinator.apk_feed, 'load_registry', side_effect=lambda path: {'branch': path.parent.parent.name}):
                for channel, branch in [('stable', 'main'), ('alpha', 'develop'), ('beta', 'develop')]:
                    registry, candidate = coordinator.baseline_configuration(channel, root / 'develop', root / 'main')
                    self.assertEqual(registry['branch'], branch)
                    self.assertEqual(candidate['branch'], branch)

    def test_full_only_relay_keeps_signed_feed_origin_and_creates_no_source_releases(self):
        selection = {'channel': 'alpha', 'new_feed': False, 'platform': {'version': '1.0.0'},
                     'components': {'component': {'release_tag': 'v1.0.0'}},
                     'previous_feed': {'release_tag': 'platform-1.0.0-feed-4', 'sha256': 'a' * 64,
                                       'repository_scope': 'platform',
                                       'source': {'repository': 'carmanspb/k2-unlocked-package-feed'}},
                     'orchestration': {'request_id': 123, 'workflow_commit': 'b' * 40, 'full_firmware': True}}
        source = {'repository': coordinator.REPOSITORY, 'artifact_id': 456}
        candidate = coordinator.relay_candidate(selection, source)
        self.assertEqual(candidate['feed']['source'], source)
        self.assertEqual(candidate['feed']['origin_source'], selection['previous_feed']['source'])
        self.assertEqual(candidate['feed']['repository_scope'], 'platform')
        self.assertEqual(candidate['release_projects'], [])
        self.assertFalse(candidate['release_feed'])
        self.assertFalse(candidate['release_platform'])
        self.assertNotIn('version', candidate)


class SelectionBoundaryTests(unittest.TestCase):
    select = ReleaseRequestTests.select
    def test_archived_platform_cannot_replace_active_feed(self):
        plan = coordinator.make_plan(options(platform=True), PROJECTS, 123, 'a' * 40)
        with self.assertRaisesRegex(ValueError, 'archived Platform major'):
            self.select(plan, PROJECTS, {'version': '0.9.0', 'source': {},
                                       'rootfs_sha256': 'b' * 64, 'release_required': True})

    def test_one_service_change_keeps_other_service_versions_and_unselected_components(self):
        plan = coordinator.make_plan(options(**{'platform-services': True}), PROJECTS, 123, 'a' * 40)
        projects = copy.deepcopy(PROJECTS)
        projects[SERVICES]['prepared'] = {'source': {'run_id': 321}, 'release_required': True,
            'packages': {'k2-system': {'version': '2.0.1', 'sha256': 'c' * 64},
                         'k2-network': {'version': '1.0.0', 'sha256': 'b' * 64}}}
        result = self.select(plan, projects)
        self.assertTrue(result['new_feed'])
        self.assertEqual(result['components'][FLUIDD], {'release_tag': 'v1.2.3'})
        self.assertEqual(result['history']['k2-network'], [{'version': '1.0.0', 'source_commit': 'a' * 40}])

    def test_stable_rebuild_cannot_replace_a_validated_rootfs_before_approval(self):
        plan = coordinator.make_plan(options(channel='stable', platform=True, **{'force-rebuild': True}),
                                     PROJECTS, 123, 'a' * 40)
        platform = {'version': '1.0.0', 'source': {}, 'rootfs_sha256': 'e' * 64, 'release_required': True}
        with self.assertRaisesRegex(ValueError, 'Platform 1.0.0.*' + 'f' * 64 + '.*' + 'e' * 64):
            self.select(plan, PROJECTS, platform)
        self.assertTrue(self.select(plan, PROJECTS, dict(platform, rootfs_sha256='f' * 64))['no_op'])
        self.assertTrue(self.select(plan, PROJECTS, dict(platform, version='1.0.1'))['new_feed'])
        for channel in ('alpha', 'beta'):
            self.assertTrue(self.select(dict(plan, channel=channel), PROJECTS, platform)['new_feed'])

    def test_stable_component_update_on_verified_platform(self):
        plan = coordinator.make_plan(options(channel='stable', platform=True, fluidd=True), PROJECTS, 123, 'a' * 40)
        projects = copy.deepcopy(PROJECTS)
        projects[FLUIDD]['prepared'] = {'source': {'run_id': 333}, 'release_required': True,
                                      'packages': {FLUIDD: {'version': '1.2.4', 'sha256': 'b' * 64}}}
        platform = {'version': '1.0.0', 'source': {'run_id': 321}, 'rootfs_sha256': 'f' * 64,
                    'release_required': False}
        result = self.select(plan, projects, platform)
        self.assertTrue(result['new_feed'])
        self.assertEqual(result['platform']['source'], platform['source'])
        self.assertFalse(result['orchestration']['release_platform'])

    def test_unchanged_platform_is_noop(self):
        plan = coordinator.make_plan(options(platform=True), PROJECTS, 123, 'a' * 40)
        result = self.select(plan, PROJECTS, {'version': '1.0.0', 'source': {},
                                            'rootfs_sha256': 'f' * 64, 'release_required': False})
        self.assertTrue(result['no_op'])


class OperatorFixtureTests(unittest.TestCase):
    def test_dispatch_examples_use_the_complete_current_interface(self):
        projects = {name: {'repository': 'carmanspb/' + name} for name in coordinator.OPTIONS.values()}
        folder = Path(__file__).parent / 'fixtures/release-requests'
        for path in folder.glob('*.json'):
            with self.subTest(path=path.name):
                value = json.loads(path.read_text())
                plan = coordinator.make_plan(value, projects, 123, 'a' * 40)
                self.assertTrue(plan['components'] or plan['platform'] or plan['full_firmware'])


class RequestCleanupTests(unittest.TestCase):
    def test_noop_cleanup_uses_atomic_exact_source_precondition(self):
        plan = {'request_id': 123, 'workflow_commit': 'a' * 40}
        with patch.object(coordinator, 'api', return_value={'object': {'sha': 'a' * 40}}), \
                patch.dict(coordinator.os.environ, {'ROOT_TOKEN': 'fixture-token'}), \
                patch.object(coordinator, 'delete_owned_ref') as delete:
            coordinator.finish_noop(plan)
        delete.assert_called_once_with(coordinator.REPOSITORY, 'heads/repo/release-request-123', 'a' * 40, 'fixture-token')

    def test_changed_request_is_never_deleted(self):
        with patch.object(coordinator, 'api', return_value={'object': {'sha': 'b' * 40}}), \
                patch.object(coordinator, 'delete_owned_ref') as delete, self.assertRaisesRegex(ValueError, 'changed request'):
            coordinator.finish_noop({'request_id': 123, 'workflow_commit': 'a' * 40})
        delete.assert_not_called()


class InitialBaselineTests(unittest.TestCase):
    def bundle(self, root, *, missing=()):
        import io
        import tarfile
        import hashlib
        key = coordinator.apk_feed.PUBLIC_KEY.read_bytes()
        digest = lambda value: hashlib.sha256(value).hexdigest()
        files = {'keys/k2-unlocked.rsa.pub': key, 'armv7/Packages.adb': b'index'}
        packages = {}
        for name in coordinator.apk_feed.EXPECTED_PACKAGES.difference(missing):
            asset = name + '-1.0.0-r0.apk'
            payload = ('fixture:' + name).encode()
            files['armv7/' + asset] = payload
            packages[name] = {'asset': asset, 'sha256': digest(payload)}
        value = {'schema_version': 1, 'platform_version': '1.0.0', 'platform_release': 'v1.0.0',
                 'architecture': 'armv7', 'signed': True, 'candidate_channel': 'alpha', 'signing_key_sha256': digest(key),
                 'index_sha256': digest(b'index'), 'packages': packages}
        files['manifest.json'] = json.dumps(value).encode()
        bundle = root / 'signed-fixture.tar.gz'
        with tarfile.open(bundle, 'w:gz') as archive:
            for name, payload in files.items():
                member = tarfile.TarInfo(name)
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
        return bundle, value

    def test_empty_registry_requires_complete_alpha_and_writes_metadata_only_checkpoint(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            registry = {'schema_version': 1, 'signing_key_sha256': coordinator.apk_feed.digest(coordinator.apk_feed.PUBLIC_KEY),
                        'channels': {}}
            for branch in ('main', 'develop'):
                config = root / branch / 'config'
                config.mkdir(parents=True)
                (config / 'apk-feeds.json').write_text(json.dumps(registry))
            read = unittest.mock.Mock()
            with patch.dict(sys.modules, {'read_previous_feed': SimpleNamespace(read_previous=read)}), \
                    patch.dict(coordinator.os.environ, {'GITHUB_RUN_ID': '123', 'GITHUB_SHA': 'a' * 40}), \
                    patch('release_preflight.preflight') as preflight, \
                    patch.object(coordinator, 'acquire_request') as acquire:
                for invalid in (options(fluidd=True), options(channel='stable', platform=True)):
                    with self.assertRaisesRegex(ValueError, 'empty channel'):
                        coordinator.initialize(invalid, PROJECTS, root / 'develop', root / 'baseline', root / 'main')
                acquire.assert_not_called()
                preflight.side_effect = ValueError('Release dependency preflight failed')
                with self.assertRaisesRegex(ValueError, 'dependency preflight failed'):
                    coordinator.initialize(options(platform=True, **{'release-all-components': True}), PROJECTS,
                                           root / 'develop', root / 'rejected', root / 'main')
                acquire.assert_not_called()
                self.assertFalse((root / 'rejected/baseline.json').exists())
                preflight.side_effect = None
                coordinator.initialize(options(platform=True, **{'release-all-components': True}), PROJECTS,
                                       root / 'develop', root / 'baseline', root / 'main')
                acquire.assert_called_once()
            read.assert_not_called()
            saved = json.loads((root / 'baseline/baseline.json').read_text())
            self.assertIsNone(saved['manifest'])
            self.assertIsNone(saved['previous_feed'])
            self.assertFalse((root / 'baseline/apk-feed.tar.gz').exists())

    def test_initial_selection_has_no_previous_feed_and_includes_every_source(self):
        plan = coordinator.make_plan(options(platform=True, **{'release-all-components': True}), PROJECTS, 123, 'a' * 40)
        components = {name: {**project, 'prepared': {'source': {'repository': project['repository']}}}
                      for name, project in PROJECTS.items()}
        for release_required in (True, False):
            with self.subTest(release_required=release_required):
                platform = {'version': '0.1.0-alpha.1', 'release_required': release_required, 'source': {'run_id': 321}}
                result = coordinator.bootstrap_selection(
                    plan, components, platform, [], next_tag=lambda version, tags: f'platform-{version}-feed-1',
                )
                self.assertNotIn('previous_feed', result)
                self.assertTrue(result['new_feed'])
                self.assertEqual(result['platform']['source'], platform['source'])
                self.assertEqual(set(result['components']), set(PROJECTS))
                self.assertEqual(result['orchestration']['feed_release_tag'], 'platform-0.1.0-alpha.1-feed-1')
                self.assertIs(result['orchestration']['release_platform'], release_required)
        with self.assertRaisesRegex(ValueError, 'verified Platform preparation'):
            coordinator.bootstrap_selection(plan, components, None, [], next_tag=None)

    def test_first_request_unpacks_a_real_bundle_before_acquiring_the_request(self):
        self.check_model_additions({'k2-print-watch'})

    def test_model_upgrade_also_selects_existing_service(self):
        self.check_model_additions(set())

    def check_model_additions(self, missing):
        import shutil
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = 'k2-unlocked-print-watch'
            projects = {
                **PROJECTS,
                SERVICES: {**PROJECTS[SERVICES], 'services': ['k2-system', 'k2-network', 'k2-print-watch']},
                model: {'repository': 'carmanspb/' + model, 'package': coordinator.apk_feed.BED_DEBRIS_MODEL},
            }
            failed = model + '-failed-print'
            projects[failed] = {'repository': 'carmanspb/' + model, 'model': 'failed-print',
                                'package': coordinator.apk_feed.FAILED_PRINT_MODEL}
            bundle, manifest = self.bundle(root, missing=missing)
            registry = {'schema_version': 1, 'signing_key_sha256': manifest['signing_key_sha256'],
                        'channels': {}, 'prerelease_channels': {'alpha': {'1': {'release_tag': 'platform-1.0.0-feed-3', 'sha256': coordinator.apk_feed.digest(bundle)}}}}
            for branch in ['main', 'develop']:
                config = root / branch / 'config'
                config.mkdir(parents=True)
                (config / 'apk-feeds.json').write_text(json.dumps(registry))
            reader = SimpleNamespace(read_previous=lambda prior, target: Path(shutil.copyfile(bundle, target)))
            with patch.dict(sys.modules, {'read_previous_feed': reader}), \
                    patch.dict(coordinator.os.environ, {'GITHUB_RUN_ID': '123', 'GITHUB_SHA': 'a' * 40}), \
                    patch.object(coordinator.apk_feed, 'verify_signatures') as signatures, \
                    patch.object(coordinator, 'previous_firmware', return_value=None), \
                    patch('release_preflight.preflight'), \
                    patch.object(coordinator, 'acquire_request') as acquire:
                coordinator.initialize(options(fluidd=True), projects, root / 'develop', root / 'baseline', root / 'main')
            signatures.assert_called_once()
            acquire.assert_called_once()
            saved = json.loads((root / 'baseline/baseline.json').read_text())
            self.assertEqual(saved['manifest'], manifest)
            self.assertEqual(saved['plan']['components'], sorted([FLUIDD, SERVICES, model, failed]))
            self.assertEqual((root / 'baseline/apk-feed.tar.gz').read_bytes(), bundle.read_bytes())
