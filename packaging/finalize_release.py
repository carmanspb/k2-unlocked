"""Finalize one immutable coordinated release after validated firmware assembly."""

import argparse
import base64
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tomllib
import zipfile

import combined_release_notes as combined
import finalization_assets as assets
import finalization_state as state
import release_candidate_ready as readiness

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def read_access(token_variable='READ_TOKEN'):
    original = os.environ.get('GH_TOKEN')
    if os.environ.get(token_variable):
        os.environ['GH_TOKEN'] = os.environ[token_variable]
    try:
        yield
    finally:
        if original is None:
            os.environ.pop('GH_TOKEN', None)
        else:
            os.environ['GH_TOKEN'] = original


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def dependencies():
    sys.path.insert(0, str(ROOT / '.release-tools/scripts'))
    import assembly_gate
    import candidate_sources
    import publish_prepared_components
    renderer = load_file('finalization_notes', ROOT / '.notes-tools/.github/actions/release-notes/render.py')
    return candidate_sources, assembly_gate, publish_prepared_components, renderer


class Finalizer:
    def __init__(self, work, providers=None, projects=None):
        self.work = Path(work).resolve()
        self.work.mkdir(parents=True, exist_ok=True)
        self.transport, self.gate, self.publisher, self.renderer = providers or dependencies()
        self.projects = projects if projects is not None else tomllib.loads(
            (ROOT / '.release-tools/config/projects.toml').read_text())['projects']

    def candidate_at(self, source):
        try:
            record = self.transport.github_json(state.REPOSITORY, 'contents/config/release-candidate.json?ref=' + source)
        except Exception as error:
            if '(HTTP 404)' in (getattr(error, 'stderr', '') or ''):
                return None, None
            raise
        if record.get('type') != 'file' or record.get('size', 0) > 4 * 1024 * 1024:
            raise ValueError('Release candidate must be a bounded committed file')
        raw = base64.b64decode(record['content'])
        return json.loads(raw), hashlib.sha256(raw).hexdigest()

    def flags(self, candidate):
        selected = candidate.get('release_projects')
        if (not isinstance(selected, list) or any(not isinstance(name, str) for name in selected)
                or len(set(selected)) != len(selected) or set(selected) - self.projects.keys()):
            raise ValueError('Finalization requires an exact configured publication project list')
        for flag in ('full_firmware', 'release_platform', 'release_feed'):
            if type(candidate.get(flag)) is not bool:
                raise ValueError('Finalization requires explicit boolean publication choices')
        if candidate['release_platform'] and 'source' not in candidate['platform']:
            raise ValueError('Platform publication requires a prepared candidate source')
        return state.request(candidate)

    def event(self, name, event):
        if name == 'workflow_dispatch':
            request = event.get('inputs', {}).get('request-id', '')
            if not re.fullmatch('[1-9][0-9]*', str(request)):
                raise ValueError('Manual finalization resumes one exact existing request checkpoint')
            checkpoint = state.find(int(request))
            if checkpoint is None:
                raise ValueError('No persisted checkpoint exists for this release request')
            return None, None, checkpoint, None
        if name == 'push':
            if event.get('ref') != 'refs/heads/main' or event.get('deleted'):
                return None
            promotion, before = event['after'], event.get('before', '')
            if not all(re.fullmatch('[0-9a-f]{40}', value) and value != '0' * 40
                       for value in (promotion, before)):
                raise ValueError('Main finalization requires exact pre- and post-promotion commits')
            _, previous = self.candidate_at(before)
            _, current = self.candidate_at(promotion)
            if current is None or current == previous:
                return None  # CI-only or other unrelated main change is not a promotion of a new selection.
            source = self.transport.stable_source(state.REPOSITORY, promotion)
            candidate, checksum = self.candidate_at(source)
            if checksum != current:
                raise ValueError('Main candidate differs from its approved promotion source')
            if not candidate or 'orchestration' not in candidate or candidate.get('channel') != 'stable':
                return None
            return candidate, checksum, state.find(self.flags(candidate)['request_id']), promotion
        if name == 'workflow_run':
            run = event['workflow_run']
            if (run.get('conclusion') != 'success' or run.get('head_repository', {}).get('full_name') != state.REPOSITORY
                    or not readiness.trusted(run)):
                return None
            if run['head_branch'] == 'main':
                # A retired or empty selection completes the version job successfully but skips assembly.
                # It has no identity artifact and must not trigger finalization.
                jobs = self.transport.github_json(state.REPOSITORY,
                    f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100")['jobs']
                assembly = [job for job in jobs if job['name'] == 'Validate the selected feed and assemble requested firmware']
                if len(assembly) == 1 and assembly[0]['conclusion'] == 'skipped':
                    return None
                # Do not independently require the job on this page: the
                # shared attempt-aware selector validates the exact successful
                # emitter and artifact interval, including inherited jobs.
                identity = readiness.read_identity(run)
                if identity is None:
                    raise ValueError('Trusted main assembly has no candidate identity')
                if 'verification_only' in identity:
                    return None  # Validation-only runs never create a publication checkpoint or promotion.
                source = identity['source_commit']
            else:
                source = readiness.source_for_run(run)
            candidate, checksum = self.candidate_at(source)
            if not candidate or 'orchestration' not in candidate or candidate.get('channel') not in {'alpha', 'beta', 'stable'}:
                return None
            return candidate, checksum, state.find(self.flags(candidate)['request_id']), None
        raise ValueError('Unsupported finalization event')

    def approved(self, source, checksum):
        main = self.transport.github_json(state.REPOSITORY, 'branches/main')['commit']['sha']
        try:
            promotion, promoted = self.transport.verified_main_promotion(state.REPOSITORY, main)
            _, selected = self.candidate_at(promoted)
            if selected == checksum and readiness.same_inputs(source, promoted):
                return promotion
        except ValueError:
            pass
        return None

    def stable_run(self, candidate_checksum, promotion):
        promoted = self.transport.stable_source(state.REPOSITORY, promotion)
        selected, raw = readiness.candidate(promoted)
        result = readiness.find(promoted, selected, raw)
        return result

    def pending_promotion(self, candidate, checksum):
        (self.work / 'promotion.json').write_text(json.dumps({
            'selection': candidate, 'candidate_sha256': checksum}, sort_keys=True) + '\n')

    def read_assembly(self, run_id, promotion, artifact_id=None, run_attempt=None):
        descriptor = self.gate.artifact_source(state.REPOSITORY, run_id, self.gate.ASSEMBLE, 'firmware-candidate', artifact_id, run_attempt)
        if artifact_id is not None and descriptor['artifact_id'] != artifact_id:
            raise ValueError('Finalization must retain the checkpoint assembly artifact')
        selected, inputs, feed = self.gate.verify_assembly(run_id, self.work / 'assembly',
                                                         promotion, descriptor['artifact_id'], descriptor.get('run_attempt'))
        with zipfile.ZipFile(self.work / 'assembly/firmware.zip') as archive:
            files = self.transport.members(archive)
            identity = self.transport.read_json(archive, files, 'release-identity.json')
        if 'verification_only' in identity:
            raise ValueError('Validation-only assembly cannot authorize finalization')
        if descriptor.get('branch') == 'main':
            if (identity.get('workflow_commit') != descriptor['workflow_commit']
                    or identity.get('source_branch') != 'develop' or identity.get('workflow_ref') != 'main'
                    or not re.fullmatch('[0-9a-f]{40}', identity.get('source_commit', ''))):
                raise ValueError('Main assembly identity differs from its verified workflow descriptor')
            # The gate verified the exact receipt; retain its integration source, not the control commit.
            descriptor.update(source_commit=identity['source_commit'], source_branch='develop')
        self.flags(selected)
        return descriptor, selected, inputs, feed, identity

    def recover_assembly_event(self, event):
        inputs = event.get('inputs', {})
        request = inputs.get('request-id', '')
        assembly = inputs.get('assembly-run-id', '')
        if not assembly:
            return 'workflow_dispatch', event
        if not all(re.fullmatch('[1-9][0-9]*', str(value)) for value in (request, assembly)):
            raise ValueError('Recovery requires exact release request and assembly run IDs')
        checkpoint = state.find(int(request))
        if checkpoint is not None:
            if checkpoint['assembly_run_id'] != int(assembly):
                raise ValueError('Recovery assembly differs from the persisted checkpoint')
            return 'workflow_dispatch', event
        run = self.transport.github_json(state.REPOSITORY, 'actions/runs/' + str(assembly))
        if (run['id'] != int(assembly) or run['status'] != 'completed'
                or run['conclusion'] != 'success' or not readiness.trusted(run)):
            raise ValueError('Recovery requires a successful trusted assembly')
        candidate, _ = self.candidate_at(readiness.source_for_run(run))
        if not candidate or self.flags(candidate)['request_id'] != int(request):
            raise ValueError('Recovery assembly belongs to another release request')
        return 'workflow_run', {'workflow_run': run}

    def prepare(self, name, event):
        if name == 'workflow_dispatch':
            name, event = self.recover_assembly_event(event)
        selected = self.event(name, event)
        if selected is None:
            return None
        candidate, checksum, checkpoint, promotion = selected
        if checkpoint is not None:
            if not state.checkpoint_active(checkpoint):
                return None
            plan, notes = state.load(checkpoint, self.work, self.transport)
            if state.lease(plan['selection']) is None:
                return None
            self.restore(plan, notes)
            return plan, notes, False
        if state.lease(candidate) is None:
            return None
        if name == 'workflow_run' and candidate['channel'] == 'stable':
            promotion = self.approved(readiness.source_for_run(event['workflow_run']), checksum)
            if promotion is None:
                self.pending_promotion(candidate, checksum)
                return None
        run = ({'run_id': event['workflow_run']['id'], 'run_attempt': event['workflow_run'].get('run_attempt')}
               if name == 'workflow_run' else self.stable_run(checksum, promotion))
        if run['run_id'] is None:
            self.pending_promotion(candidate, checksum)
            return None
        source, actual, inputs, feed, identity = self.read_assembly(run['run_id'], promotion, run_attempt=run.get('run_attempt'))
        if actual != candidate or identity['candidate_sha256'] != checksum:
            raise ValueError('Assembled candidate differs from the exact committed release request')
        previous = assets.previous_full_release(source['source_commit'], self.transport,
                                                actual['channel'], identity.get('tag'))
        prior_feed = assets.previous_feed(previous, self.work, self.transport, self.gate)
        canonical = (self.transport.stable_source(state.REPOSITORY, promotion)
                     if promotion else source['source_commit'])
        notes = b''
        if actual['full_firmware']:
            with zipfile.ZipFile(self.work / 'assembly/firmware.zip') as archive:
                notes = archive.read('distribution-notes.md')
        notes_baseline = combined.baseline(prior_feed, self.projects, self.transport.github_json)
        plan = {'schema_version': 1, 'assembly': source, 'selection': actual, 'identity': identity,
                'promotion_sha': promotion, 'canonical_source': canonical,
                'notes_sha256': hashlib.sha256(notes).hexdigest(),
                'notes_baseline': notes_baseline,
                'previous_full_release_id': previous['release']['id'] if previous else None}
        self.write(plan, notes)
        return plan, notes, True

    def restore(self, plan, notes):
        source, selected, _, _, identity = self.read_assembly(plan['assembly']['run_id'],
            plan.get('promotion_sha'), plan['assembly']['artifact_id'], plan['assembly'].get('run_attempt'))
        if source != plan['assembly'] or selected != plan['selection'] or identity != plan['identity']:
            raise ValueError('Retry must resume the exact persisted assembly and candidate identity')
        self.write(plan, notes)

    def write(self, plan, notes):
        folder = self.work / 'plan'
        folder.mkdir()
        (folder / 'plan.json').write_text(json.dumps(plan, indent=2, sort_keys=True) + '\n')
        (folder / 'combined-notes.md').write_bytes(notes)

    def plan(self):
        folder = self.work / 'plan'
        plan = json.loads((folder / 'plan.json').read_text())
        if 'verification_only' in plan['identity']:
            raise ValueError('Validation-only assembly cannot authorize publication')
        notes = (folder / 'combined-notes.md').read_bytes()
        with read_access():
            checkpoint = state.find(state.request(plan['selection'])['request_id'])
            if checkpoint is None:
                raise ValueError('Release writes require a persisted checkpoint and owned active request')
            active = state.lease(plan['selection'])
        if active is None:
            raise ValueError('Release writes require a persisted checkpoint and owned active request')
        state.verify_plan(plan, notes, checkpoint)
        return plan, notes

    def promote(self):
        planned = json.loads((self.work / 'promotion.json').read_text())
        candidate, checksum = planned['selection'], planned['candidate_sha256']
        if state.lease(candidate) is None:
            return
        head = state.api('branches/develop')['commit']['sha']
        selected, current = self.candidate_at(head)
        if current != checksum or state.request(selected) != state.request(candidate):
            return
        main = state.api('branches/main')['commit']['sha']
        token = os.environ['PROMOTION_TOKEN']
        if not self.transport.source_contains(state.REPOSITORY, head, main):
            open_prs = state.api('pulls?state=open&base=main&head=carmanspb:develop')
            same = [pull for pull in open_prs if pull['head']['ref'] == 'develop'
                    and (pull['head'].get('repo') or {}).get('full_name') == state.REPOSITORY]
            if len(same) > 1:
                raise ValueError('Multiple develop-to-main promotion PRs are open')
            if not same:
                body = ('## Summary\n\nPromoted the verified stable candidate from develop to main.\n\n'
                        '## Testing & Verification\n\nThe required release/candidate-ready status verifies the exact '
                        'candidate and successful assembly before merging.\n\n'
                        '## Risks & Deployment Notes\n\nThe owner reviews and merges this promotion. '
                        'Release publication follows the approved merge automatically.\n')
                pull = state.api('pulls', method='POST', token=token,
                    body={'head': 'develop', 'base': 'main', 'title': 'ci: promote verified develop to main', 'body': body})
                state.api(f"issues/{pull['number']}/labels", method='POST', token=token, body={'labels': ['skip-changelog']})
        result = readiness.evaluate(head)
        if not result['ready'] and not result['pending']:
            dispatcher = load_file('validation_dispatch', ROOT / '.dispatch-tools/scripts/workflow_dispatch.py')
            original = os.environ.get('GH_TOKEN')
            os.environ['GH_TOKEN'] = token
            try:
                dispatcher.dispatch(state.REPOSITORY, 'assemble-candidate.yml', 'main',
                                    {'channel': candidate['channel'], 'candidate-source': head}, {state.REPOSITORY})
            finally:
                if original is None:
                    os.environ.pop('GH_TOKEN', None)
                else:
                    os.environ['GH_TOKEN'] = original
            result['pending'] = True
        readiness.report(head, result)

    def components(self):
        plan, _ = self.plan()
        selected = plan['selection']['release_projects']
        if not selected:
            return
        with read_access():
            receipt = self.publisher.verify(plan['assembly']['run_id'], selected, self.work / 'components',
                plan.get('promotion_sha'), plan['assembly']['artifact_id'], plan['assembly'].get('run_attempt'))
        self.publisher.publish(receipt)

    def platform(self):
        plan, _ = self.plan()
        if not plan['selection']['release_platform']:
            return
        module = load_file('finalization_platform', ROOT / '.platform-publisher/.github/scripts/publish-platform.py')
        module.WORK = self.work / 'platform'
        os.environ['PROMOTION_SHA'] = plan.get('promotion_sha') or ''
        os.environ['ASSEMBLY_ARTIFACT_ID'] = str(plan['assembly']['artifact_id'])
        os.environ['ASSEMBLY_RUN_ATTEMPT'] = str(plan['assembly'].get('run_attempt', ''))
        with read_access():
            version, checksums, required = module.prepare(plan['selection']['platform']['source'], str(plan['assembly']['run_id']))
        source = plan['selection']['platform']['source']
        module.publish(version, source, checksums, required)
        if required:
            module.record_component_tags(version, source)

    def root_and_feed(self):
        plan, notes = self.plan()
        folder = self.work / 'assembly'
        if self.transport.digest(folder / 'firmware.zip') != plan['assembly']['sha256']:
            raise ValueError('Staged firmware candidate changed before final publication')
        feed = self.gate.signed_manifest(folder / 'apk-feed.tar.gz')
        if 'notes_baseline' in plan:
            with read_access('DRAFT_NOTES_TOKEN'):
                notes = combined.generate(feed, plan['notes_baseline'], notes.decode(),
                                          self.projects, self.transport.github_json).encode()
        root = assets.stage_root(plan, folder / 'firmware.zip', self.work / 'root-assets', notes, self.transport)
        signed = assets.stage_feed(plan, folder / 'apk-feed.tar.gz', feed, self.work / 'feed-assets', notes, self.transport)
        records = []
        if root is not None:
            (root / 'apk-feed-manifest.json').write_text(json.dumps(feed, indent=2, sort_keys=True) + '\n')
            records.append(assets.release_record(state.REPOSITORY, plan['identity']['tag'], plan['canonical_source'],
                plan['assembly']['sha256'], root, plan['selection']['channel'], self.transport))
        if signed is not None:
            source = plan['selection']['feed']['source']
            records.append(assets.release_record(self.gate.FEED, plan['selection']['feed']['release_tag'],
                source['source_commit'], source['sha256'], signed, plan['selection']['channel'], self.transport))
        self.publisher.publish({'schema_version': 1, 'releases': records})


def emit_outputs(result, work, projects=None):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        if result is None:
            output.write('selected=false\n')
            output.write('needs-promotion=' + str((work / 'promotion.json').exists()).lower() + '\n')
            return
        plan, _, fresh = result
        selected = plan['selection']
        providers = {projects[name]['repository'].split('/')[1] if projects else name
                     for name in selected['release_projects']}
        if selected['release_platform']:
            providers.add('k2-unlocked-platform')
        final = set()
        if selected['full_firmware']:
            final.add('k2-unlocked')
        if selected['release_feed']:
            final.add('k2-unlocked-package-feed')
        values = {'selected': 'true', 'new-checkpoint': str(fresh).lower(),
                  'providers': ','.join(sorted(providers)), 'final': ','.join(sorted(final)),
                  'projects': json.dumps(selected['release_projects']),
                  'checker-platform': ('v' + selected['platform']['version']
                                       if selected['full_firmware'] and selected['channel'] == 'stable' else ''),
                  'platform': str(selected['release_platform']).lower()}
        for key, value in values.items():
            output.write(key + '=' + value + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('plan', 'checkpoint', 'promote', 'components', 'platform', 'root-feed', 'complete'))
    parser.add_argument('--work', type=Path, default=Path('work/release-finalization'))
    parser.add_argument('--event-file', type=Path, default=os.environ.get('GITHUB_EVENT_PATH'))
    parser.add_argument('--event-name', default=os.environ.get('GITHUB_EVENT_NAME'))
    parser.add_argument('--plan-artifact-id')
    args = parser.parse_args()
    finalizer = Finalizer(args.work)
    if args.mode == 'plan':
        emit_outputs(finalizer.prepare(args.event_name, json.loads(args.event_file.read_text())), args.work, finalizer.projects)
    elif args.mode == 'checkpoint':
        plan = json.loads((args.work / 'plan/plan.json').read_text())
        state.save(plan, os.environ['GITHUB_RUN_ID'], args.plan_artifact_id)
    elif args.mode == 'promote':
        finalizer.promote()
    elif args.mode == 'components':
        finalizer.components()
    elif args.mode == 'platform':
        finalizer.platform()
    elif args.mode == 'root-feed':
        finalizer.root_and_feed()
    else:
        plan, _ = finalizer.plan()
        state.complete(plan)
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as output:
            output.write('Finalized release request ' + str(state.request(plan['selection'])['request_id']) + '.\n')


if __name__ == '__main__':
    main()
