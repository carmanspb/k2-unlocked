"""Run the nightly selector against synthetic Actions responses."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class Nightly(unittest.TestCase):
    def select(self, event, seen, *, platform='2', config='3', klipper='4', ui='1',
               revision='a' * 40, harness='b' * 64, bus='5', policy='6'):
        workflows = Path(__file__).resolve().parents[2] / '.github/workflows'
        workflow = (workflows / 'nightly-klipper.yml').read_text()
        script = textwrap.dedent(workflow.split('        run: |\n', 1)[1].split('\n  validate:', 1)[0])
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        output = directory / 'outputs'
        output.touch()
        # Simulate gh's filtered output. Run 22 is package-only, run 21 full.
        fake = directory / 'gh'
        fake.write_text("""#!/bin/bash
case "$*" in
    *commits*) echo "$REVISION" ;;
    *head_sha*) echo "$REVISION" ;;
    *release-candidate.json*) echo "$BASELINE" ;;
    *klipper-nightly-passed*) echo "$SEEN" ;;
    *firmware-candidate*) printf '21\\n22\\n' ;;
    *runs/22/jobs*) ;;
    *runs/21/jobs*) echo 'Assemble and validate firmware' ;;
    *runs/22*) echo 22 ;;
    *runs/21*) echo 21 ;;
    *) exit 1 ;;
esac
""")
        fake.chmod(0o700)
        baseline = {'version_inputs': {'platform': platform, 'packages': {
            'k2-unlocked-klipper': klipper, 'k2-unlocked-config': config,
            'k2-unlocked-touchscreen': ui, 'k2-unlocked-hardware-bus': bus,
            'k2-hardware-bus': policy}}}
        env = dict(os.environ, BASELINE=json.dumps(baseline), REVISION=revision,
                   HARNESS=harness, EVENT=event, SEEN=str(seen), GITHUB_REPOSITORY='test/repo',
                   GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(directory / 'summary'),
                   PATH=str(directory) + ':' + os.environ['PATH'])
        subprocess.run(['bash', '-eo', 'pipefail', '-c', script], env=env, check=True)
        return output.read_text()

    def test_skip_package_only_and_use_previous_full_assembly(self):
        self.assertIn('candidate=21', self.select('schedule', 0))

    def test_every_night_runs_even_with_unchanged_successful_inputs(self):
        self.assertIn('candidate=21', self.select('schedule', 1))
        self.assertIn('candidate=21', self.select('workflow_dispatch', 1))

    def test_changed_inputs_and_unrelated_updates(self):
        def key(**kwargs):
            result = self.select('schedule', 0, **kwargs)
            return dict(line.split('=') for line in result.splitlines())['fingerprint']

        original = key()
        self.assertEqual(key(ui='2'), original)
        for change in (dict(platform='3'), dict(config='4'), dict(klipper='5'),
                       dict(revision='f' * 40), dict(harness='e' * 64),
                       dict(bus='6'), dict(policy='7')):
            with self.subTest(change=change):
                self.assertNotEqual(key(**change), original)

    def test_missing_baseline_version_never_marks_success(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.select('schedule', 1, platform=None)
