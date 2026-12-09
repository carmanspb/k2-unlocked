"""Include independently released updates since the prior actual firmware."""

from pathlib import Path
import re
import sys
from subprocess import CalledProcessError
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import combined_release_notes as notes

CAMERA = 'carmanspb/k2-unlocked-camera'
PROJECT = 'k2-unlocked-camera'


class CombinedNotesTests(unittest.TestCase):
    def setUp(self):
        self.projects = {PROJECT: {'repository': CAMERA, 'package': PROJECT}}
        self.current = {'candidate_sources': {'packages': {PROJECT: {'candidate_source': {'source_commit': 'new'}}}}}
        self.previous = {'component_releases': {PROJECT: 'v1.0.0'}}
        self.render = Mock(return_value='approved categorized notes')
        self.renderer = SimpleNamespace(
            COMMIT_HEADER=re.compile(r'^(?P<kind>[a-z]+)(?:\([^)\r\n]+\))?(?P<breaking>!)?:\s+(?P<title>.+)$'),
            TEMPLATE=SimpleNamespace(read_text=lambda: 'approved template'), render=self.render)
        self.pulls = [self.pull(1, 'old', 'fix: Old change'),
                      self.pull(2, 'independent', 'fix(camera): Fixed preview'),
                      self.pull(3, 'future', 'feat: Unselected future change'),
                      self.pull(4, 'docs', 'docs: Explain camera', 'documentation')]

    def pull(self, number, source, title, label=None):
        return {'number': number, 'merge_commit_sha': source, 'title': title,
                'merged_at': '2026-12-07T00:00:00Z', 'labels': [{'name': label}] if label else []}

    def api(self, repository, endpoint):
        if endpoint == 'commits/v1.0.0':
            return {'sha': 'previous'}
        if endpoint.startswith('pulls?'):
            return self.pulls if repository == CAMERA else []
        if endpoint.startswith('compare/'):
            before, after = endpoint.removeprefix('compare/').split('...')
            included = {'new': {'old', 'independent'}, 'previous': {'old'}}
            return {'status': 'ahead' if before in included.get(after, set()) else 'diverged'}
        raise AssertionError(endpoint)

    def test_updates_already_released_independently_are_included_in_next_firmware(self):
        result = notes.generate(self.current, self.previous, 'root-new', 'root-old', 'v2.0.0', 'v1.0.0',
                                self.projects, self.renderer, self.api)
        self.assertEqual(result, 'approved categorized notes')
        pulls = self.render.call_args.args[1]
        self.assertEqual([pull['title'] for pull in pulls], ['fix(camera): Camera: Fixed preview ([#2](https://github.com/carmanspb/k2-unlocked-camera/pull/2))'])
        self.assertEqual(self.render.call_args.args[0], 'approved template')
        self.assertEqual(self.render.call_args.args[2:5], (notes.DISTRIBUTION, 'v2.0.0', 'v1.0.0'))

    def test_old_or_unselected_source_changes_do_not_leak_into_notes(self):
        self.pulls[1]['merge_commit_sha'] = 'future'
        notes.generate(self.current, self.previous, 'root-new', 'root-old', 'root-new', 'v1.0.0',
                       self.projects, self.renderer, self.api)
        self.assertFalse(self.render.call_args.args[1])

    def test_conventional_headers_breaking_footer_and_historical_titles_are_preserved(self):
        self.pulls = [
            self.pull(1, 'independent', 'feat!: New protocol'),
            {**self.pull(2, 'independent', 'fix(camera): Restore preview', 'skip-changelog'),
             'body': 'BREAKING CHANGE: New camera API'},
            self.pull(3, 'independent', 'docs: Explain setup'),
            self.pull(4, 'independent', 'Historical change'),
        ]
        rows = notes.included_changes(CAMERA, 'previous', 'new', self.renderer, self.api)
        self.assertEqual([row['title'].split(' ([#')[0] for row in rows], [
            'feat!: Camera: New protocol', 'fix(camera): Camera: Restore preview',
            'docs: Camera: Explain setup', 'Camera: Historical change',
        ])
        self.assertEqual(rows[1]['body'], 'BREAKING CHANGE: New camera API')

    def test_legacy_assembly_sources_remain_a_verifiable_baseline(self):
        sources = notes.source_map({'_source_revisions': {CAMERA: 'old'}}, self.projects, self.api)
        self.assertEqual(sources, {CAMERA: 'old'})

    def test_disconnected_historical_pr_is_excluded(self):
        def compare(repository, endpoint):
            if endpoint == 'compare/old...new':
                raise CalledProcessError(1, ['gh'], stderr='gh: No common ancestor between old and new. (HTTP 404)')
            return self.api(repository, endpoint)
        rows = notes.included_changes(CAMERA, 'previous', 'new', self.renderer, compare)
        self.assertEqual([row['number'] for row in rows], [2])

    def test_other_api_failures_are_not_hidden(self):
        for message in ('gh: Not Found (HTTP 404)', 'gh: Forbidden (HTTP 403)'):
            api = Mock(side_effect=CalledProcessError(1, ['gh'], stderr=message))
            with self.assertRaises(CalledProcessError):
                notes.contains(CAMERA, 'old', 'new', api)
