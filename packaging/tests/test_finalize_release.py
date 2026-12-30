"""Resume exact source choices and publish only the selected release phases."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zipfile
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import finalize_release as finalize


class FinalizerTests(unittest.TestCase):
    def test_checker_follows_stable_firmware_even_with_retained_platform(self):
        for full, channel, publish, expected in (
                (True, 'stable', False, 'v2.0.6'), (True, 'stable', True, 'v2.0.6'),
                (False, 'stable', False, ''), (True, 'beta', True, ''), (True, 'alpha', False, '')):
            selection = dict(channel=channel, full_firmware=full, release_platform=publish,
                             platform={'version': '2.0.6'}, release_feed=False, release_projects=[])
            with self.subTest(selection=selection), tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / 'output'
                with patch.dict('os.environ', GITHUB_OUTPUT=str(output)):
                    finalize.emit_outputs(({'selection': selection}, None, True), Path(folder))
                values = dict(line.split('=', 1) for line in output.read_text().splitlines())
                self.assertEqual(values['checker-platform'], expected)


    def test_replacement_notes_use_tagged_withdrawn_firmware(self):
        record = dict(tag_name='v5.3.0', draft=True, prerelease=False, created_at='2026-12-24',
                      target_commitish='a' * 40, published_at='2026-12-24T22:11:33Z',
                      assets=[{'name': 'k2-unlocked-v5.3.0.zip'}, {'name': 'apk-feed-manifest.json'}])
        transport = Mock()
        transport.github_json.return_value = {'object': {'sha': 'a' * 40}}
        with patch.object(finalize.assets.subprocess, 'check_output', return_value=json.dumps([[record]])):
            previous = finalize.assets.previous_full_release('b' * 40, transport, 'stable', 'v5.3.1')
        self.assertEqual(previous, {'source': 'a' * 40, 'release': record})

    def test_beta_notes_compare_against_prior_complete_beta_draft(self):
        rows = [{'tag_name': tag, 'draft': True, 'prerelease': True, 'created_at': tag,
                 'target_commitish': 'a' * 40,
                 'assets': [{'name': f'k2-unlocked-{tag}.zip'}, {'name': 'apk-feed-manifest.json'}]}
                for tag in ('v1.0.0-beta.1', 'v1.0.0-beta.2', 'v1.1.0-alpha.1')]
        with patch.object(finalize.assets.subprocess, 'check_output', return_value=json.dumps([rows])):
            prior = finalize.assets.previous_full_release('b' * 40, Mock(), 'beta', 'v1.0.0-beta.2')
            self.assertEqual(prior['release'], rows[0])
            self.assertIsNone(finalize.assets.previous_full_release('b' * 40, Mock()))


    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.publisher = SimpleNamespace(verify=Mock(return_value={'schema_version': 1, 'releases': []}), publish=Mock())
        self.transport = SimpleNamespace(digest=lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                                         github_json=Mock(), stable_source=Mock(return_value='c' * 40))
        self.gate = SimpleNamespace(FEED='carmanspb/k2-unlocked-package-feed')
        self.finalizer = finalize.Finalizer(self.root, (self.transport, self.gate, self.publisher, None),
                                            projects={'k2-unlocked-camera': {'repository': 'carmanspb/k2-unlocked-camera'}})
        self.selection = {'channel': 'alpha', 'full_firmware': False, 'release_platform': False,
            'release_feed': True, 'release_projects': ['k2-unlocked-camera'],
            'platform': {'version': '1.2.3'}, 'orchestration': {'request_id': 123, 'workflow_commit': 'a' * 40},
            'feed': {'release_tag': 'platform-1.2.3-feed-9', 'source': {'source_commit': 'e' * 40, 'sha256': 'f' * 64}}}
        self.notes = b'exact saved combined notes'
        self.plan = {'schema_version': 1, 'selection': self.selection,
            'assembly': {'run_id': 7, 'artifact_id': 8, 'source_commit': 'b' * 40, 'sha256': 'c' * 64},
            'promotion_sha': None, 'canonical_source': 'b' * 40, 'identity': {'tag': None, 'version': None},
            'notes_sha256': hashlib.sha256(self.notes).hexdigest()}
        self.checkpoint = {'request_id': 123, 'assembly_run_id': 7, 'assembly_artifact_id': 8,
                           'assembly_source': 'b' * 40, 'promotion_sha': None}

    def owned(self):
        return (patch.object(finalize.state, 'find', return_value=self.checkpoint),
                patch.object(finalize.state, 'lease', return_value='heads/repo/release-request-123'))

    def test_manual_retry_uses_exact_saved_plan_without_selecting_another_run(self):
        with (patch.object(finalize.state, 'find', return_value=self.checkpoint),
              patch.object(finalize.state, 'load', return_value=(self.plan, self.notes)),
              patch.object(finalize.state, 'checkpoint_active', return_value=True),
              patch.object(finalize.state, 'lease', return_value='owned'),
              patch.object(self.finalizer, 'restore') as restore,
              patch.object(self.finalizer, 'stable_run') as select):
            result = self.finalizer.prepare('workflow_dispatch', {'inputs': {'request-id': '123'}})
            self.assertEqual(result, (self.plan, self.notes, False))
            restore.assert_called_once_with(self.plan, self.notes)
            select.assert_not_called()
            self.publisher.publish.assert_not_called()

    def test_manual_recovery_uses_exact_trusted_assembly_before_checkpoint(self):
        run = {'id': 7, 'status': 'completed', 'conclusion': 'success',
               'head_repository': {'full_name': finalize.state.REPOSITORY}, 'head_branch': 'develop',
               'path': finalize.readiness.WORKFLOW, 'event': 'push', 'head_sha': 'b' * 40}
        self.transport.github_json.return_value = run
        event = {'inputs': {'request-id': '123', 'assembly-run-id': '7'}}
        with (patch.object(finalize.state, 'find', return_value=None),
              patch.object(self.finalizer, 'candidate_at', return_value=(self.selection, 'f' * 64))):
            self.assertEqual(self.finalizer.recover_assembly_event(event), ('workflow_run', {'workflow_run': run}))
            with self.assertRaisesRegex(ValueError, 'another release request'):
                self.finalizer.recover_assembly_event({'inputs': {'request-id': '124', 'assembly-run-id': '7'}})
            run['head_branch'] = 'untrusted'
            with self.assertRaisesRegex(ValueError, 'successful trusted'):
                self.finalizer.recover_assembly_event(event)

    def test_manual_recovery_cannot_replace_checkpoint_assembly(self):
        with patch.object(finalize.state, 'find', return_value=self.checkpoint):
            with self.assertRaisesRegex(ValueError, 'persisted checkpoint'):
                self.finalizer.recover_assembly_event({'inputs': {'request-id': '123', 'assembly-run-id': '9'}})

    def test_failed_or_fork_assembly_event_does_not_finalize(self):
        for run in ({'conclusion': 'failure'}, {'conclusion': 'success', 'head_repository': {'full_name': 'fork/root'}}):
            self.assertIsNone(self.finalizer.prepare('workflow_run', {'workflow_run': run}))
        self.publisher.publish.assert_not_called()

    def test_release_writes_require_checkpoint_and_owned_active_lease(self):
        self.finalizer.write(self.plan, self.notes)
        with (patch.object(finalize.state, 'find', return_value=None),
              patch.object(finalize.state, 'lease') as lease,
              self.assertRaisesRegex(ValueError, 'persisted checkpoint')):
            self.finalizer.components()
        lease.assert_not_called()
        self.publisher.verify.assert_not_called()
        self.publisher.publish.assert_not_called()

    def test_component_verification_uses_read_token_then_restores_selected_write_token(self):
        self.finalizer.write(self.plan, self.notes)
        def verify(*args):
            import os
            self.assertEqual(os.environ['GH_TOKEN'], 'read-scoped')
            self.assertEqual(args, (7, ['k2-unlocked-camera'], self.root / 'components', None, 8, None))
            return {'schema_version': 1, 'releases': []}
        self.publisher.verify.side_effect = verify
        one, two = self.owned()
        with one, two, patch.dict('os.environ', GH_TOKEN='write-selected', READ_TOKEN='read-scoped'):
            self.finalizer.components()
            import os
            self.assertEqual(os.environ['GH_TOKEN'], 'write-selected')
        self.publisher.publish.assert_called_once()

    def test_resume_rejects_new_assembly_or_changed_notes(self):
        changed = deepcopy(self.plan['assembly'])
        changed['artifact_id'] = 99
        with patch.object(self.finalizer, 'read_assembly', return_value=(changed, self.selection, {}, {}, self.plan['identity'])):
            with self.assertRaisesRegex(ValueError, 'exact persisted assembly'):
                self.finalizer.restore(self.plan, self.notes)
        self.finalizer.write(self.plan, b'changed notes')
        one, two = self.owned()
        with one, two, self.assertRaisesRegex(ValueError, 'combined notes'):
            self.finalizer.plan()

    def test_root_firmware_is_optional_and_feed_is_always_last(self):
        self.plan['identity'] = {'version': '1.2.3-alpha.1', 'tag': 'v1.2.3-alpha.1'}
        assembly = self.root / 'assembly'
        assembly.mkdir()
        (assembly / 'firmware.zip').write_bytes(b'original assembled firmware')
        (assembly / 'apk-feed.tar.gz').write_bytes(b'original signed feed')
        self.plan['assembly']['sha256'] = self.transport.digest(assembly / 'firmware.zip')
        self.gate.signed_manifest = Mock(return_value={'signed': True})
        root_assets, feed_assets = self.root / 'root', self.root / 'feed'
        for path in (root_assets, feed_assets):
            path.mkdir()
            (path / 'release-notes.md').write_bytes(self.notes)
        for full, release_feed, expected in [(True, True, ['carmanspb/k2-unlocked', self.gate.FEED]),
                                             (False, True, [self.gate.FEED]), (True, False, ['carmanspb/k2-unlocked'])]:
            self.selection.update(full_firmware=full, release_feed=release_feed)
            with (patch.object(self.finalizer, 'plan', return_value=(self.plan, self.notes)),
                  patch.object(finalize.assets, 'stage_root', return_value=root_assets if full else None),
                  patch.object(finalize.assets, 'stage_feed', return_value=feed_assets if release_feed else None)):
                self.finalizer.root_and_feed()
            records = self.publisher.publish.call_args.args[0]['releases']
            self.assertEqual([record['repository'] for record in records], expected)
            self.assertTrue(all(record['channel'] == 'alpha' for record in records))

    def test_final_release_uses_reviewed_notes_with_separate_token(self):
        self.plan['identity'] = {'version': '1.2.3-alpha.1', 'tag': 'v1.2.3-alpha.1'}
        self.plan['notes_baseline'] = {'tags': {}, 'sources': {}}
        self.selection.update(full_firmware=True, release_feed=False)
        assembly = self.root / 'assembly'
        assembly.mkdir()
        (assembly / 'firmware.zip').write_bytes(b'original assembled firmware')
        self.plan['assembly']['sha256'] = self.transport.digest(assembly / 'firmware.zip')
        self.gate.signed_manifest = Mock(return_value={'signed': True})

        def reviewed(*args):
            import os
            self.assertEqual(os.environ['GH_TOKEN'], 'notes-only')
            self.assertEqual(args[2], self.notes.decode())
            return 'owner-reviewed combined notes'

        with (patch.object(self.finalizer, 'plan', return_value=(self.plan, self.notes)),
              patch.object(finalize.combined, 'generate', side_effect=reviewed),
              patch.object(finalize.assets, 'stage_root', return_value=None) as root,
              patch.object(finalize.assets, 'stage_feed', return_value=None),
              patch.dict('os.environ', GH_TOKEN='publication', DRAFT_NOTES_TOKEN='notes-only')):
            self.finalizer.root_and_feed()
            self.assertEqual(root.call_args.args[3], b'owner-reviewed combined notes')
            import os
            self.assertEqual(os.environ['GH_TOKEN'], 'publication')

    def test_checkpoint_selection_flags_cannot_be_ambiguous(self):
        for key in ('full_firmware', 'release_platform', 'release_feed'):
            with self.assertRaisesRegex(ValueError, 'explicit boolean'):
                self.finalizer.flags(dict(self.selection, **{key: 'true'}))

    def test_successful_stable_assembly_waits_for_promotion_without_freezing_checkpoint(self):
        selected = dict(self.selection, channel='stable')
        event = {'workflow_run': {'id': 7, 'head_sha': 'b' * 40, 'head_branch': 'develop',
                                  'head_repository': {'full_name': finalize.state.REPOSITORY},
                                  'event': 'push', 'path': finalize.readiness.WORKFLOW}}
        with (patch.object(self.finalizer, 'event', return_value=(selected, 'f' * 64, None, None)),
              patch.object(finalize.state, 'lease', return_value='owned'),
              patch.object(self.finalizer, 'approved', return_value=None),
              patch.object(self.finalizer, 'read_assembly') as assembly):
            self.assertIsNone(self.finalizer.prepare('workflow_run', event))
            self.assertTrue((self.root / 'promotion.json').is_file())
            self.assertFalse((self.root / 'plan').exists())
            assembly.assert_not_called()
            self.publisher.publish.assert_not_called()

    def test_approved_matching_stable_assembly_proceeds_without_creating_another_pr(self):
        selected = dict(self.selection, channel='stable')
        source = self.plan['assembly']
        identity = {'tag': None, 'candidate_sha256': 'f' * 64}
        event = {'workflow_run': {'id': 7, 'head_sha': 'b' * 40, 'head_branch': 'develop',
                                  'head_repository': {'full_name': finalize.state.REPOSITORY},
                                  'event': 'push', 'path': finalize.readiness.WORKFLOW}}
        with (patch.object(self.finalizer, 'event', return_value=(selected, 'f' * 64, None, None)),
              patch.object(finalize.state, 'lease', return_value='owned'),
              patch.object(self.finalizer, 'approved', return_value='d' * 40),
              patch.object(self.finalizer, 'read_assembly', return_value=(source, selected, {}, {}, identity)),
              patch.object(finalize.assets, 'previous_full_release', return_value=None),
              patch.object(finalize.assets, 'previous_feed', return_value={})):
            plan, _, fresh = self.finalizer.prepare('workflow_run', event)
            self.assertTrue(fresh)
            self.assertEqual(plan['promotion_sha'], 'd' * 40)
            self.assertFalse((self.root / 'promotion.json').exists())

    def test_promotion_reuses_existing_pr_and_live_assembly_without_dispatch(self):
        self.finalizer.pending_promotion(self.selection, 'f' * 64)
        self.transport.source_contains = Mock(return_value=False)
        pull = {'head': {'ref': 'develop', 'repo': {'full_name': finalize.state.REPOSITORY}}}
        calls = []
        def api(endpoint, **kwargs):
            calls.append((endpoint, kwargs))
            if endpoint.startswith('branches/'):
                return {'commit': {'sha': 'a' * 40}}
            return [pull]
        with (patch.object(finalize.state, 'lease', return_value='owned'),
              patch.object(finalize.state, 'api', side_effect=api),
              patch.object(self.finalizer, 'candidate_at', return_value=(self.selection, 'f' * 64)),
              patch.object(finalize.readiness, 'evaluate', return_value={'ready': False, 'pending': True, 'run_id': None}),
              patch.object(finalize.readiness, 'report') as report,
              patch.object(finalize, 'load_file') as dispatcher,
              patch.dict('os.environ', PROMOTION_TOKEN='selected-promotion')):
            self.finalizer.promote()
            dispatcher.assert_not_called()
            report.assert_called_once()
            self.assertTrue(all(not kwargs.get('method') for _, kwargs in calls))

    def test_promotion_opens_same_repo_pr_after_successful_assembly(self):
        self.finalizer.pending_promotion(self.selection, 'f' * 64)
        self.transport.source_contains = Mock(return_value=False)
        def api(endpoint, **kwargs):
            if endpoint.startswith('branches/'):
                return {'commit': {'sha': 'a' * 40}}
            if endpoint.startswith('pulls?'):
                return []
            return {'number': 42}
        with (patch.object(finalize.state, 'lease', return_value='owned'),
              patch.object(finalize.state, 'api', side_effect=api) as calls,
              patch.object(self.finalizer, 'candidate_at', return_value=(self.selection, 'f' * 64)),
              patch.object(finalize.readiness, 'evaluate', return_value={'ready': True, 'pending': False, 'run_id': 7}),
              patch.object(finalize.readiness, 'report'),
              patch.dict('os.environ', PROMOTION_TOKEN='selected-promotion')):
            self.finalizer.promote()
            created = next(call for call in calls.call_args_list if call.args == ('pulls',))
            self.assertEqual(created.kwargs['body']['head'], 'develop')
            self.assertEqual(created.kwargs['body']['base'], 'main')
            self.assertEqual(created.kwargs['token'], 'selected-promotion')
            self.publisher.publish.assert_not_called()

    def test_successful_main_noop_selection_skips_finalization(self):
        run = {'head_branch': 'main', 'head_repository': {'full_name': finalize.state.REPOSITORY},
               'path': finalize.readiness.WORKFLOW, 'event': 'workflow_dispatch',
               'conclusion': 'success', 'id': 9, 'run_attempt': 2}
        self.transport.github_json.return_value = {'jobs': [
            {'name': 'Validate the selected feed and assemble requested firmware', 'conclusion': 'skipped'}]}
        with patch.object(finalize.readiness, 'read_identity') as identity:
            self.assertIsNone(self.finalizer.event('workflow_run', {'workflow_run': run}))
            identity.assert_not_called()
        self.publisher.publish.assert_not_called()

    def test_main_partial_rerun_defers_inherited_assembly_proof_to_exact_artifact_selector(self):
        run = {'head_branch': 'main', 'head_repository': {'full_name': finalize.state.REPOSITORY},
               'path': finalize.readiness.WORKFLOW, 'event': 'workflow_dispatch',
               'status': 'completed', 'conclusion': 'success', 'id': 9, 'run_attempt': 2}
        # Finalization's first jobs page need not contain the earlier successful
        # emitter; the shared selector alone must verify its exact artifact.
        self.transport.github_json.return_value = {'jobs': [{'name': 'Scribbler', 'conclusion': 'success'}]}
        with (patch.object(finalize.readiness, 'read_identity', return_value={'source_commit': 'b' * 40}) as identity,
              patch.object(self.finalizer, 'candidate_at', return_value=(self.selection, 'f' * 64)),
              patch.object(finalize.state, 'find', return_value=None)):
            self.assertEqual(self.finalizer.event('workflow_run', {'workflow_run': run}),
                             (self.selection, 'f' * 64, None, None))
            identity.assert_called_once_with(run)
        with (patch.object(finalize.readiness, 'read_identity', side_effect=ValueError('Expected one exact artifact')),
              self.assertRaisesRegex(ValueError, 'Expected one exact artifact')):
            self.finalizer.event('workflow_run', {'workflow_run': run})
        self.publisher.publish.assert_not_called()

    def test_validation_only_main_rerun_never_creates_checkpoint_or_publication(self):
        run = {'head_branch': 'main', 'head_repository': {'full_name': finalize.state.REPOSITORY},
               'path': finalize.readiness.WORKFLOW, 'event': 'workflow_dispatch',
               'status': 'completed', 'conclusion': 'success', 'id': 9, 'run_attempt': 2}
        self.transport.github_json.return_value = {'jobs': [
            {'name': 'Validate the selected feed and assemble requested firmware', 'conclusion': 'success'}]}
        with (patch.object(finalize.readiness, 'read_identity', return_value={'verification_only': True}),
              patch.object(self.finalizer, 'candidate_at') as candidate,
              patch.object(finalize.state, 'find') as find):
            self.assertIsNone(self.finalizer.prepare('workflow_run', {'workflow_run': run}))
            candidate.assert_not_called()
            find.assert_not_called()
            self.assertFalse((self.root / 'promotion.json').exists())
            self.assertFalse((self.root / 'plan').exists())
        self.transport.github_json.return_value = run
        with (patch.object(finalize.readiness, 'read_identity', return_value={'verification_only': True}),
              patch.object(finalize.state, 'find', return_value=None),
              self.assertRaisesRegex(ValueError, 'cannot authorize finalization')):
            self.finalizer.recover_assembly_event({'inputs': {'request-id': '123', 'assembly-run-id': '9'}})
        self.publisher.publish.assert_not_called()

    def test_validation_only_receipt_cannot_resume_a_persisted_write_plan(self):
        self.plan['identity']['verification_only'] = True
        self.finalizer.write(self.plan, self.notes)
        with (patch.object(finalize.state, 'find') as find,
              self.assertRaisesRegex(ValueError, 'cannot authorize publication')):
            self.finalizer.components()
        find.assert_not_called()
        self.publisher.publish.assert_not_called()

    def test_approved_workflow_retry_uses_prior_verified_promotion_not_ci_only_head(self):
        self.transport.github_json.return_value = {'commit': {'sha': 'd' * 40}}
        self.transport.verified_main_promotion = Mock(return_value=('c' * 40, 'b' * 40))
        with patch.object(self.finalizer, 'candidate_at', return_value=(self.selection, 'f' * 64)):
            self.assertEqual(self.finalizer.approved('b' * 40, 'f' * 64), 'c' * 40)
        self.transport.verified_main_promotion.assert_called_once_with(finalize.state.REPOSITORY, 'd' * 40)

    def test_ci_only_main_push_does_not_resume_prior_release(self):
        event = {'ref': 'refs/heads/main', 'before': 'a' * 40, 'after': 'd' * 40}
        self.transport.stable_source = Mock(side_effect=AssertionError('not a candidate promotion'))
        with (patch.object(self.finalizer, 'candidate_at', return_value=(self.selection, 'f' * 64)),
              patch.object(finalize.state, 'find') as find):
            self.assertIsNone(self.finalizer.event('push', event))
            find.assert_not_called()
        self.transport.stable_source.assert_not_called()
        self.publisher.publish.assert_not_called()

    def test_changed_candidate_main_push_verifies_actual_stable_promotion(self):
        event = {'ref': 'refs/heads/main', 'before': 'a' * 40, 'after': 'd' * 40}
        selection = dict(self.selection, channel='stable')
        self.transport.stable_source = Mock(return_value='b' * 40)
        def candidate(source):
            return (None, None) if source == 'a' * 40 else (selection, 'f' * 64)
        with (patch.object(self.finalizer, 'candidate_at', side_effect=candidate),
              patch.object(finalize.state, 'find', return_value=None)):
            self.assertEqual(self.finalizer.event('push', event), (selection, 'f' * 64, None, 'd' * 40))
        self.transport.stable_source.assert_called_once_with(finalize.state.REPOSITORY, 'd' * 40)

    def test_completed_request_skips_expired_saved_artifacts_on_later_promotions(self):
        with (patch.object(self.finalizer, 'event', return_value=(self.selection, 'f' * 64, self.checkpoint, 'd' * 40)),
              patch.object(finalize.state, 'checkpoint_active', return_value=False),
              patch.object(finalize.state, 'load', side_effect=ValueError('expired artifact')) as load):
            self.assertIsNone(self.finalizer.prepare('push', {}))
            load.assert_not_called()
            self.publisher.publish.assert_not_called()

    def test_resume_selects_frozen_artifact_before_considering_later_duplicate_names(self):
        self.gate.ASSEMBLE = '.github/workflows/assemble-candidate.yml'
        self.gate.artifact_source = Mock(return_value=self.plan['assembly'])
        self.gate.verify_assembly = Mock(return_value=(self.selection, {}, {}))
        self.transport.members = lambda archive: {info.filename: info for info in archive.infolist()}
        self.transport.read_json = lambda archive, files, name: json.loads(archive.read(files[name]))
        (self.root / 'assembly').mkdir()
        with zipfile.ZipFile(self.root / 'assembly/firmware.zip', 'w') as archive:
            archive.writestr('release-identity.json', json.dumps(self.plan['identity']))
        self.finalizer.read_assembly(7, None, 8)
        self.gate.artifact_source.assert_called_once_with(finalize.state.REPOSITORY, 7, self.gate.ASSEMBLE,
                                                         'firmware-candidate', 8, None)

    def test_main_assembly_keeps_verified_integration_sha_in_finalization_descriptor(self):
        self.gate.ASSEMBLE = '.github/workflows/assemble-candidate.yml'
        descriptor = dict(self.plan['assembly'], branch='main', source_commit='e' * 40,
                          workflow_commit='e' * 40)
        self.gate.artifact_source = Mock(return_value=descriptor)
        self.gate.verify_assembly = Mock(return_value=(self.selection, {}, {}))
        self.transport.members = lambda archive: {info.filename: info for info in archive.infolist()}
        self.transport.read_json = lambda archive, files, name: json.loads(archive.read(files[name]))
        (self.root / 'assembly').mkdir()
        record = dict(self.plan['identity'], source_commit='b' * 40, source_branch='develop',
                      workflow_commit='e' * 40, workflow_ref='main')
        with zipfile.ZipFile(self.root / 'assembly/firmware.zip', 'w') as archive:
            archive.writestr('release-identity.json', json.dumps(record))
        actual, *_ = self.finalizer.read_assembly(7, None, 8)
        self.assertEqual((actual['source_commit'], actual['workflow_commit']), ('b' * 40, 'e' * 40))
        self.assertEqual(actual['source_branch'], 'develop')
        record['verification_only'] = True
        with zipfile.ZipFile(self.root / 'assembly/firmware.zip', 'w') as archive:
            archive.writestr('release-identity.json', json.dumps(record))
        with self.assertRaisesRegex(ValueError, 'cannot authorize finalization'):
            self.finalizer.read_assembly(7, None, 8)

    def test_restore_and_publish_preserve_saved_successful_attempt(self):
        self.plan['assembly']['run_attempt'] = 1
        with patch.object(self.finalizer, 'read_assembly', return_value=(self.plan['assembly'], self.selection, {}, {}, self.plan['identity'])) as read:
            self.finalizer.restore(self.plan, self.notes)
            read.assert_called_once_with(7, None, 8, 1)
        with patch.object(self.finalizer, 'plan', return_value=(self.plan, self.notes)):
            self.finalizer.components()
            self.publisher.verify.assert_called_once_with(7, ['k2-unlocked-camera'], self.root / 'components', None, 8, 1)

    def test_platform_finalization_records_internal_component_baselines_only(self):
        source = {'source_commit': 'a' * 40}
        self.plan['selection'].update(release_platform=True, platform={'source': source})
        module = SimpleNamespace(prepare=Mock(return_value=('1.2.3', {'rootfs.tar': 'digest'}, True)),
                                 publish=Mock(), record_component_tags=Mock())
        with (patch.object(self.finalizer, 'plan', return_value=(self.plan, self.notes)),
              patch.object(finalize, 'load_file', return_value=module),
              patch.dict('os.environ', {}, clear=False)):
            self.finalizer.platform()
        module.publish.assert_called_once_with('1.2.3', source, {'rootfs.tar': 'digest'}, True)
        module.record_component_tags.assert_called_once_with('1.2.3', source)
