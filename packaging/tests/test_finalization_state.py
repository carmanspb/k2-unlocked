"""Keep exact release handles and ownership across failed finalization runs."""

from copy import deepcopy
import hashlib
import io
import json
import tempfile
from types import SimpleNamespace
import zipfile
from pathlib import Path
import sys
import subprocess
import unittest

from git_fixture_env import isolate_git_fixture
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import finalization_state as state


class FinalizationCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.candidate = {'orchestration': {'request_id': 123, 'workflow_commit': 'a' * 40}}
        self.plan = {'schema_version': 1, 'selection': self.candidate,
                     'assembly': {'run_id': 7, 'artifact_id': 8, 'source_commit': 'b' * 40},
                     'promotion_sha': 'c' * 40, 'notes_sha256': hashlib.sha256(b'notes').hexdigest()}
        self.refs = {'heads/repo/release-request-123': 'a' * 40}
        self.writes = []

    def api(self, endpoint, *, method='GET', body=None, control=False, missing=False):
        if method == 'POST':
            self.assertTrue(control)
            self.writes.append((method, endpoint, body))
            self.refs[body['ref'].removeprefix('refs/')] = body['sha']
            return {}
        if method == 'DELETE':
            self.assertTrue(control)
            self.writes.append((method, endpoint, None))
            del self.refs[endpoint.removeprefix('git/refs/')]
            return None
        if endpoint.startswith('git/matching-refs/'):
            prefix = endpoint.removeprefix('git/matching-refs/')
            return [{'ref': 'refs/' + name, 'object': {'type': 'commit', 'sha': source}}
                    for name, source in self.refs.items() if name.startswith(prefix)]
        if endpoint.startswith('git/ref/'):
            name = endpoint.removeprefix('git/ref/')
            source = self.refs.get(name)
            return {'object': {'type': 'commit', 'sha': source}} if source else None
        if endpoint == 'actions/artifacts/10':
            return {'name': 'release-finalization-plan', 'workflow_run': {'id': 9}}
        raise AssertionError(endpoint)

    def test_checkpoint_keeps_exact_artifact_promotion_and_plan_before_release_writes(self):
        with patch.object(state, 'api', side_effect=self.api):
            name = state.save(self.plan, 9, 10)
            checkpoint = state.find(123)
            self.assertEqual(checkpoint['assembly_run_id'], 7)
            self.assertEqual(checkpoint['assembly_artifact_id'], 8)
            self.assertEqual(checkpoint['promotion_sha'], 'c' * 40)
            self.assertEqual(checkpoint['plan_artifact_id'], 10)
            self.assertEqual(self.refs[name.removeprefix('refs/')], 'b' * 40)
            state.verify_plan(self.plan, b'notes', checkpoint)
            self.assertEqual(state.save(self.plan, 9, 10), name)
            self.assertEqual(len(self.writes), 1)

    def test_checkpoint_waits_for_artifact_visibility(self):
        calls = 0
        def delayed(endpoint, **kwargs):
            nonlocal calls
            if endpoint == 'actions/artifacts/10':
                calls += 1
                if calls == 1:
                    self.assertTrue(kwargs['missing'])
                    return None
            return self.api(endpoint, **kwargs)
        with (patch.object(state, 'api', side_effect=delayed),
              patch.object(state.time, 'sleep') as sleep):
            state.save(self.plan, 9, 10)
            self.assertEqual(calls, 2)
            sleep.assert_called_once_with(5)

    def test_new_run_cannot_replace_saved_assembly_or_notes(self):
        with patch.object(state, 'api', side_effect=self.api):
            state.save(self.plan, 9, 10)
            checkpoint = state.find(123)
            altered = deepcopy(self.plan)
            altered['assembly']['artifact_id'] = 88
            with self.assertRaisesRegex(ValueError, 'immutable assembly'):
                state.verify_plan(altered, b'notes', checkpoint)
            with self.assertRaisesRegex(ValueError, 'combined notes'):
                state.verify_plan(self.plan, b'new notes', checkpoint)

    def test_partial_failure_leaves_the_lease_and_checkpoint_available(self):
        with patch.object(state, 'api', side_effect=self.api):
            state.save(self.plan, 9, 10)
            self.assertEqual(state.lease(self.candidate), 'heads/repo/release-request-123')
            self.assertIsNotNone(state.find(123))
            self.assertFalse(any(method == 'DELETE' for method, _, _ in self.writes))

    def test_complete_removes_all_owned_references_without_creating_a_marker(self):
        def delete(repository, references, token):
            self.assertEqual(repository, state.REPOSITORY)
            for name, expected in references.items():
                name = name.removeprefix('refs/')
                self.assertEqual(self.refs[name], expected)
                del self.refs[name]
        with patch.object(state, 'api', side_effect=self.api), \
                patch.object(state, 'delete_completed_refs', side_effect=delete), \
                patch.dict('os.environ', CONTROL_TOKEN='fixture-token'):
            state.save(self.plan, 9, 10)
            state.complete(self.plan)
        self.assertEqual(self.refs, {})
        self.assertEqual([method for method, _, _ in self.writes], ['POST'])

    def test_complete_removes_matching_legacy_completion_marker(self):
        self.refs['heads/repo/release-finalized-123'] = 'b' * 40
        with patch.object(state, 'api', side_effect=self.api), \
                patch.object(state, 'delete_completed_refs') as delete, \
                patch.dict('os.environ', CONTROL_TOKEN='fixture-token'):
            checkpoint = state.save(self.plan, 9, 10)
            state.complete(self.plan)
        delete.assert_called_once_with(state.REPOSITORY, {
            'heads/repo/release-request-123': 'a' * 40,
            checkpoint: 'b' * 40,
            'heads/repo/release-finalized-123': 'b' * 40}, 'fixture-token')

    def test_changed_lease_is_never_deleted(self):
        self.refs['heads/repo/release-request-123'] = 'f' * 40
        with patch.object(state, 'api', side_effect=self.api), self.assertRaisesRegex(ValueError, 'different coordinator'):
            state.complete(self.plan)
        self.assertFalse(self.writes)

    def test_missing_or_malformed_request_is_rejected(self):
        for candidate in ({}, {'orchestration': {'request_id': True}},
                          {'orchestration': {'request_id': 123, 'workflow_commit': 'main'}}):
            with self.assertRaises(ValueError):
                state.request(candidate)

    def test_saved_plan_from_feature_workflow_or_expired_artifact_is_rejected(self):
        checkpoint = {'plan_artifact_id': 10, 'plan_run_id': 9}
        run = {'head_sha': 'd' * 40, 'head_repository': {'full_name': state.REPOSITORY},
               'head_branch': 'main', 'path': state.WORKFLOW, 'event': 'workflow_run'}
        artifact = {'id': 10, 'name': 'release-finalization-plan', 'expired': False,
                    'workflow_run': {'id': 9, 'head_sha': 'd' * 40}}
        for changed, source in [(dict(artifact, expired=True), run),
                                (artifact, dict(run, head_branch='feature/unsafe')),
                                (artifact, dict(run, path='.github/workflows/other.yml'))]:
            with (patch.object(state, 'api', side_effect=[changed, source]),
                  self.assertRaisesRegex(ValueError, 'trusted finalization control')):
                state.load(checkpoint, Path('/unused'), None)

    def test_failed_old_main_run_can_resume_exact_verified_plan_after_main_advances(self):
        checkpoint = {'request_id': 123, 'assembly_run_id': 7, 'assembly_artifact_id': 8,
                      'assembly_source': 'b' * 40, 'promotion_sha': 'c' * 40,
                      'plan_artifact_id': 10, 'plan_run_id': 9}
        run = {'head_sha': 'd' * 40, 'head_repository': {'full_name': state.REPOSITORY},
               'head_branch': 'main', 'path': state.WORKFLOW, 'event': 'workflow_run',
               'status': 'completed', 'conclusion': 'failure'}
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.writestr('plan.json', json.dumps(self.plan))
            archive.writestr('combined-notes.md', b'notes')
        data = stream.getvalue()
        artifact = {'id': 10, 'name': 'release-finalization-plan', 'expired': False,
            'workflow_run': {'id': 9, 'head_sha': 'd' * 40},
            'digest': 'sha256:' + hashlib.sha256(data).hexdigest()}
        transport = SimpleNamespace(github_json=lambda *args: {'commit': {'sha': 'e' * 40}},
            source_contains=lambda repository, before, after: before == 'd' * 40 and after == 'e' * 40,
            digest=lambda path: hashlib.sha256(path.read_bytes()).hexdigest(),
            members=lambda archive: {info.filename: info for info in archive.infolist()},
            read_json=lambda archive, files, name: json.loads(archive.read(files[name])))
        def download(*args, **kwargs):
            kwargs['stdout'].write(data)
        with tempfile.TemporaryDirectory() as folder, patch.object(state, 'api', side_effect=[artifact, run]), patch.object(state.subprocess, 'run', side_effect=download):
            plan, notes = state.load(checkpoint, Path(folder), transport)
            self.assertEqual(plan, self.plan)
            self.assertEqual(notes, b'notes')

    def test_completed_checkpoint_does_not_require_an_artifact_lookup(self):
        with patch.object(state, 'api', return_value=None) as api:
            self.assertFalse(state.checkpoint_active({'request_id': 123}))
            api.assert_called_once_with('git/ref/heads/repo/release-request-123', missing=True)

    def test_atomic_cleanup_cannot_delete_a_concurrently_reassigned_lease(self):
        isolate_git_fixture(self)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            remote, source = root / 'remote.git', root / 'source'
            subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True)
            subprocess.run(['git', 'init', '-q', str(source)], check=True)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(source), *args], text=True).strip()
            git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-qm', 'first')
            previous = git('rev-parse', 'HEAD')
            reference = 'heads/repo/release-request-123'
            git('push', '-q', str(remote), 'HEAD:refs/' + reference)
            git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-qm', 'new owner')
            current = git('rev-parse', 'HEAD')
            git('push', '-q', str(remote), 'HEAD:refs/' + reference)
            with patch.dict('os.environ', CONTROL_TOKEN='local-test-token'):
                with self.assertRaises(subprocess.CalledProcessError):
                    state.delete_owned_lease(reference, previous, remote=str(remote))
                self.assertTrue(git('ls-remote', str(remote), 'refs/' + reference).startswith(current))
                state.delete_owned_lease(reference, current, remote=str(remote))
                self.assertEqual(git('ls-remote', str(remote), 'refs/' + reference), '')

    def test_completed_reference_cleanup_is_atomic_when_one_checkpoint_changes(self):
        isolate_git_fixture(self)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            remote, source = root / 'remote.git', root / 'source'
            subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True)
            subprocess.run(['git', 'init', '-q', str(source)], check=True)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(source), *args], text=True).strip()
            git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-qm', 'first')
            old = git('rev-parse', 'HEAD')
            request = 'refs/heads/repo/release-request-123'
            checkpoint = 'refs/heads/repo/release-finalization-123/a-7-8/p-none/n-9-10'
            git('push', '-q', str(remote), 'HEAD:' + request, 'HEAD:' + checkpoint)
            git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-qm', 'updated checkpoint')
            current = git('rev-parse', 'HEAD')
            git('push', '-q', str(remote), 'HEAD:' + checkpoint)
            with self.assertRaises(subprocess.CalledProcessError):
                state.delete_completed_refs(state.REPOSITORY, {request: old, checkpoint: old},
                                            'fixture-token', remote=str(remote))
            self.assertTrue(git('ls-remote', str(remote), request).startswith(old))
            self.assertTrue(git('ls-remote', str(remote), checkpoint).startswith(current))
            state.delete_completed_refs(state.REPOSITORY, {request: old, checkpoint: current},
                                        'fixture-token', remote=str(remote))
            self.assertEqual(git('ls-remote', str(remote), request, checkpoint), '')

    def test_atomic_cleanup_cannot_target_source_branches_or_accept_a_non_exact_sha(self):
        for reference, source in [('refs/heads/main', 'a' * 40),
                                  ('heads/repo/release-request-123', 'main')]:
            with patch.object(state.subprocess, 'run') as write, self.assertRaises(ValueError):
                state.delete_owned_ref(state.REPOSITORY, reference, source, 'local-test-token')
            write.assert_not_called()
