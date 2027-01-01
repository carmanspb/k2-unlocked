"""Run with python3 -m unittest discover -s .github/tests."""
import io
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]


def issue(number=42, labels=(), state='open', status='Backlog', pr=False):
    result = {'number': number, 'state': state, 'status': {'name': status},
              'labels': [{'name': label} for label in labels]}
    if pr:
        result['pull_request'] = {}
    return result


class IssueStatus(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.load((ROOT / 'workflows/issue-status.yml').read_text(),
                                  Loader=yaml.BaseLoader)
        self.step = self.workflow['jobs']['synchronize']['steps'][0]
        self.statuses = [
            {'id': 3, 'name': 'Todo', 'category': 'planned'},
            {'id': 4, 'name': 'In progress', 'category': 'started'},
            {'id': 8, 'name': 'In review', 'category': 'started'},
        ]

    def run_event(self, payload, fresh=None, pages=None, event='issues',
                  statuses=None):
        requests = []

        def api(args, **kwargs):
            path = args[-1]
            self.assertIn('X-GitHub-Api-Version: 2026-03-10', args)
            if path.endswith('/planning-statuses'):
                data = self.statuses if statuses is None else statuses
            elif path.endswith('/issues?state=open&per_page=100'):
                self.assertIn('--paginate', args)
                return type('Response', (), {'stdout': '\n'.join(
                    json.dumps(page) for page in pages)})()
            else:
                number = int(path.rsplit('/', 1)[1])
                if '--method' in args:
                    self.assertEqual(args[args.index('--method') + 1], 'PATCH')
                    field = args[args.index('--raw-field') + 1]
                    self.assertEqual(args.count('--raw-field'), 1)
                    self.assertTrue(field.startswith('status='))
                    requests.append((number, field.split('=', 1)[1]))
                    data = {**fresh[number], 'status': {'name': requests[-1][1]}}
                else:
                    data = fresh[number]
            return type('Response', (), {'stdout': json.dumps(data)})()

        with (patch.dict(os.environ, GITHUB_EVENT_PATH='event.json',
                         GITHUB_EVENT_NAME=event, GITHUB_REPOSITORY='owner/repo'),
              patch('builtins.open', return_value=io.StringIO(json.dumps(payload))),
              patch('subprocess.run', side_effect=api)):
            try:
                exec(self.step['run'], {})
            except SystemExit as exc:
                self.assertEqual(exc.code, 0)
        return requests

    def event(self, label, fresh, action='labeled', original=None):
        payload = {'action': action, 'label': {'name': label},
                   'issue': original or issue(labels=[label])}
        return self.run_event(payload, {42: fresh})

    def test_mapping_and_precedence(self):
        for labels, desired in (
                (['awaiting release'], 'In review'),
                (['waiting for user'], 'In progress'),
                (['awaiting information'], 'In progress'),
                (['needs investigation'], 'Todo'),
                (['needs investigation', 'awaiting information'], 'In progress'),
                (['waiting for user', 'awaiting release'], 'In review')):
            with self.subTest(labels=labels):
                self.assertEqual(self.event(labels[0], issue(labels=labels)),
                                 [(42, desired)])

    def test_unlabeled_recalculates_but_last_removal_is_noop(self):
        self.assertEqual(self.event('awaiting release',
                                    issue(labels=['needs investigation']),
                                    'unlabeled'), [(42, 'Todo')])
        self.assertEqual(self.event('awaiting release', issue(labels=['bug']),
                                    'unlabeled'), [])

    def test_unrelated_and_unchanged_do_not_override(self):
        self.assertEqual(self.event('bug', issue(labels=['awaiting release'])), [])
        self.assertEqual(self.event('awaiting release',
                                    issue(labels=['awaiting release'],
                                          status='In review')), [])

    def test_closed_or_pr_never_mutated_even_when_event_was_open(self):
        for state, pr in [('closed', False), ('open', True)]:
            fresh = issue(labels=['awaiting release'], state=state, pr=pr)
            self.assertEqual(self.event('awaiting release', fresh), [])
            self.assertEqual(self.event('awaiting release', fresh,
                                        original=fresh), [])

    def test_backfill_default_dry_run_and_explicit_apply(self):
        pages = [[issue(11, ['awaiting release']), issue(12, ['bug']),
                  issue(13, ['needs investigation'], pr=True)],
                 [issue(14, ['waiting for user']), issue(15, ['awaiting information'])]]
        fresh = {11: issue(11, ['awaiting release']),
                 14: issue(14, ['waiting for user'], state='closed'),
                 15: issue(15, ['awaiting information'], status='In progress')}
        for value in ['false', 'true']:
            requests = self.run_event({'inputs': {'apply_backfill': value}},
                                      fresh, pages, 'workflow_dispatch')
            self.assertEqual(requests, [(11, 'In review')] if value == 'true' else [])

    def test_missing_status_configuration_fails_closed(self):
        payload = {'action': 'labeled', 'label': {'name': 'awaiting release'},
                   'issue': issue(labels=['awaiting release'])}
        with self.assertRaisesRegex(RuntimeError, 'statuses unavailable'):
            self.run_event(payload, {42: payload['issue']}, statuses=[])

    def test_trigger_permissions_and_concurrency(self):
        self.assertEqual(self.workflow['on']['issues']['types'],
                         ['labeled', 'unlabeled'])
        self.assertEqual(self.workflow['permissions'], {'issues': 'write'})
        job = self.workflow['jobs']['synchronize']
        self.assertIn('github.event.issue.number', job['concurrency']['group'])
        self.assertEqual(job['concurrency']['cancel-in-progress'], 'false')
        self.assertIn('github.event.label.name', job['if'])
        for label in ('awaiting release', 'waiting for user',
                      'awaiting information', 'needs investigation'):
            self.assertIn(label, job['if'])
