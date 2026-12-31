"""Use reviewed descriptions from the exact releases in the signed feed."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import combined_release_notes as notes

CAMERA = 'carmanspb/k2-unlocked-camera'
PROJECT = 'k2-unlocked-camera'
SOURCE = 'a' * 40


class CombinedNotesTests(unittest.TestCase):
    def setUp(self):
        self.projects = {PROJECT: {'repository': CAMERA, 'package': PROJECT}}
        self.feed = {
            'component_releases': {PROJECT: 'v1.1.0-alpha.1'},
            'candidate_sources': {'packages': {PROJECT: {'candidate_source': {'source_commit': SOURCE}}}},
        }
        self.previous = {'tags': {}, 'sources': {}}
        self.release = {'tag_name': 'v1.1.0-alpha.1', 'draft': True, 'target_commitish': SOURCE,
                        'body': '## Highlights\n\n## ✨ New Features\n\n- Owner-edited notes\n\n'
                                '## 🐛 Bug Fixes\n\n---\n\n**Full Changelog**: https://example.com'}
        self.calls = []

    def api(self, repository, endpoint):
        self.calls.append((repository, endpoint))
        self.assertEqual(repository, CAMERA)
        if endpoint.startswith('releases?'):
            return [self.release]
        if endpoint == 'commits/v1.1.0-alpha.1':
            return {'sha': SOURCE}
        raise AssertionError(endpoint)

    def test_reviewed_body_and_prepared_distribution_notes_are_reused(self):
        output = notes.generate(self.feed, self.previous, '## Highlights\n\n- Distribution change',
                                self.projects, self.api)
        self.assertTrue(output.startswith('## Summary\n\n- Distribution change\n- Owner-edited notes\n\n'))
        self.assertIn('## K2 Unlocked\n\n### Highlights\n\n- Distribution change', output)
        self.assertIn('## Camera — v1.1.0-alpha.1\n\n### ✨ New Features\n\n- Owner-edited notes', output)
        self.assertNotIn('Bug Fixes', output)
        self.assertNotIn('Full Changelog', output)
        self.assertEqual(len(self.calls), 1)

    def test_generated_summary_uses_complete_reviewed_items_before_breakdown(self):
        output = notes.generate(self.feed, self.previous, '', self.projects, self.api)
        self.assertTrue(output.startswith('## Summary\n\n- Owner-edited notes\n\n'))
        self.assertIn('## Camera — v1.1.0-alpha.1', output)
        sections = [notes.section('Platform', '## Highlights\n\n- ' + '😀' * 1000),
                    notes.section('Klipper', '## Bug Fixes\n\n- Reliable preparation.'),
                    notes.section('Camera', '## Highlights\n\n- Better video.')]
        self.assertEqual(notes.release_summary(sections),
                         '## Summary\n\n- Reliable preparation.\n- Better video.')

    def test_independent_model_tags_share_one_repository(self):
        repository = 'carmanspb/k2-unlocked-print-watch'
        projects, tags, packages, releases = {}, {}, {}, []
        for model, source in [('bed-debris', 'a' * 40), ('failed-print', 'b' * 40)]:
            package = 'k2-print-watch-model-' + model
            project = {'repository': repository, 'package': package}
            if model == 'failed-print':
                project['model'] = model
            projects[package] = project
            tags[package] = model + '-v1.0.0'
            packages[package] = {'candidate_source': {'source_commit': source}}
            releases.append({'tag_name': tags[package], 'draft': True, 'target_commitish': source, 'body': model})

        def api(repo, endpoint):
            self.assertEqual(repo, repository)
            self.assertTrue(endpoint.startswith('releases?'))
            return releases

        feed = {'component_releases': tags, 'candidate_sources': {'packages': packages}}
        output = notes.generate(feed, self.previous, '', projects, api)
        self.assertIn('Print Watch Bed Debris — bed-debris-v1.0.0', output)
        self.assertIn('Print Watch Failed Print — failed-print-v1.0.0', output)
        self.assertIn('failed-print-v1.0.0', output)
        self.previous['tags'][repository] = 'bed-debris-v1.0.0'
        output = notes.generate(feed, self.previous, '', projects, api)
        self.assertNotIn('bed-debris-v1.0.0', output)
        self.assertIn('failed-print-v1.0.0', output)

    def test_unchanged_component_omitted_without_api_lookup(self):
        self.previous['tags'][CAMERA] = self.release['tag_name']
        self.assertNotIn('Camera', notes.generate(self.feed, self.previous, '', self.projects, self.api))
        self.assertFalse(self.calls)

    def test_independent_updates_are_included_if_new_since_full_firmware(self):
        self.previous['tags'][CAMERA] = 'v1.0.0'
        self.release['draft'] = False
        self.assertIn('Owner-edited notes', notes.generate(self.feed, self.previous, '', self.projects, self.api))
        self.assertIn((CAMERA, 'commits/v1.1.0-alpha.1'), self.calls)

    def test_wrong_draft_source_is_rejected(self):
        self.release['target_commitish'] = 'b' * 40
        with self.assertRaisesRegex(ValueError, 'does not match the selected source'):
            notes.generate(self.feed, self.previous, '', self.projects, self.api)

    def test_reused_draft_requires_exact_payload_and_ancestor_source(self):
        revision = 'b' * 40
        self.release['target_commitish'] = revision
        self.release['assets'] = [{'name': 'camera.tar.gz', 'digest': 'sha256:' + 'c' * 64}]
        entry = self.feed['candidate_sources']['packages'][PROJECT]
        entry.update(repository=CAMERA, release_tag=self.release['tag_name'],
                     asset='camera.tar.gz', sha256='c' * 64)
        def api(repository, endpoint):
            if endpoint == f'compare/{revision}...{SOURCE}':
                return {'status': 'ahead'}
            return self.api(repository, endpoint)
        self.assertIn('Owner-edited notes', notes.generate(self.feed, self.previous, '', self.projects, api))
        self.release['assets'][0]['digest'] = 'sha256:' + 'd' * 64
        with self.assertRaisesRegex(ValueError, 'does not match the selected source'):
            notes.generate(self.feed, self.previous, '', self.projects, api)
        self.release['assets'][0]['digest'] = 'sha256:' + 'c' * 64
        with self.assertRaisesRegex(ValueError, 'does not match the selected source'):
            notes.generate(self.feed, self.previous, '', self.projects,
                           lambda repository, endpoint: {'status': 'diverged'} if endpoint.startswith('compare/') else self.api(repository, endpoint))

    def test_reused_services_collection_verifies_every_independently_versioned_asset(self):
        repository = 'carmanspb/k2-unlocked-platform-services'
        project = repository.split('/')[-1]
        tag = self.release['tag_name']
        revision = 'b' * 40
        projects = {project: {'repository': repository, 'services': ['settings', 'network']}}
        packages = {
            'settings': {'release_tag': tag, 'asset': 'settings.tar.gz', 'sha256': 'c' * 64},
            'network': {'release_tag': 'v1.0.0-alpha.1', 'asset': 'network.tar.gz', 'sha256': 'd' * 64},
        }
        for entry in packages.values():
            entry.update(repository=repository, candidate_source={'source_commit': SOURCE})
        feed = {'component_releases': {project: tag}, 'candidate_sources': {'packages': packages}}
        release = dict(self.release, target_commitish=revision, assets=[
            {'name': entry['asset'], 'digest': 'sha256:' + entry['sha256']}
            for entry in packages.values()
        ])

        def api(repo, endpoint):
            self.assertEqual(repo, repository)
            if endpoint.startswith('releases?'):
                return [release]
            self.assertEqual(endpoint, f'compare/{revision}...{SOURCE}')
            return {'status': 'ahead'}

        self.assertIn('Owner-edited notes', notes.generate(feed, self.previous, '', projects, api))
        release['assets'].pop()
        with self.assertRaisesRegex(ValueError, 'does not match the selected source'):
            notes.generate(feed, self.previous, '', projects, api)

    def test_legacy_assembly_sources_remain_a_verifiable_baseline(self):
        self.assertEqual(notes.baseline({'_source_revisions': {CAMERA: SOURCE}}, self.projects, self.api),
                         {'tags': {}, 'sources': {CAMERA: SOURCE}})
        self.previous['sources'][CAMERA] = SOURCE
        self.assertNotIn('Camera', notes.generate(self.feed, self.previous, '', self.projects, self.api))
        self.assertFalse(self.calls)

    def test_platform_notes_are_read_from_the_selected_release(self):
        self.feed = {'platform_release': 'v0.1.0-alpha.1',
                     'candidate_sources': {'platform': {'source_commit': SOURCE}}}
        self.release['tag_name'] = 'v0.1.0-alpha.1'
        output = notes.generate(self.feed, self.previous, '', {}, lambda repo, endpoint: [self.release])
        self.assertIn('## Platform — v0.1.0-alpha.1', output)
        self.assertIn('Owner-edited notes', output)
