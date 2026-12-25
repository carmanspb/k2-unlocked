"""Run with python3 -m unittest discover -s .github/tests (requires PyYAML)."""
import io
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]


class CompatibilityReport(unittest.TestCase):
    def setUp(self):
        self.form = yaml.safe_load((ROOT / 'ISSUE_TEMPLATE/printer_compatibility.yml').read_text())
        self.workflow = yaml.load((ROOT / 'workflows/compatibility-report.yml').read_text(), Loader=yaml.BaseLoader)
        self.step = self.workflow['jobs']['title']['steps'][0]

    def submit(self, body, title='[Compatibility report]'):
        event = json.dumps({'issue': {'number': 42, 'body': body, 'title': title}})
        with (patch.dict(os.environ, GITHUB_EVENT_PATH='event.json', GITHUB_REPOSITORY='owner/repo'),
              patch('builtins.open', return_value=io.StringIO(event)),
              patch('subprocess.run') as request):
            exec(self.step['run'], {})
        return request

    def test_all_choices(self):
        self.assertEqual(self.form['labels'], ['compatibility report'])
        self.assertIn("'compatibility report'", self.workflow['jobs']['title']['if'])
        self.assertEqual(self.workflow['on']['issues']['types'], ['opened'])
        self.assertEqual(self.workflow['permissions'], {'issues': 'write'})
        fields = self.form['body'][1:4]
        for field in fields:
            self.assertTrue(field['validations']['required'])
        model, result, stage = [field['attributes'] for field in fields]
        for printer in model['options']:
            for outcome in result['options']:
                body = '\r\n\r\n'.join('### ' + field['label'] + '\r\n\r\n' + answer for field, answer in
                                       [(model, printer), (result, outcome), (stage, stage['options'][0])])
                request = self.submit(body + '\n\n### Printer model\n\nspoof')
                request.assert_called_once_with(
                    ['gh', 'api', '--silent', '--method', 'PATCH', 'repos/owner/repo/issues/42',
                     '--raw-field', f'title=[Compatibility report] {printer} — {outcome}'], check=True)

    def test_ignore_unknown_or_incomplete_answers(self):
        for body in (None, '', '### Printer model\n\nK2 Plus',
                     '### Printer model\n\nOther\n\n### Compatibility result\n\nFailed\n\n### What did you run?\n'):
            self.submit(body).assert_not_called()

    def test_volunteer_form_has_no_report_label(self):
        form = yaml.safe_load((ROOT / 'ISSUE_TEMPLATE/volunteer.yml').read_text())
        self.assertNotIn('compatibility report', form.get('labels', []))
