"""Run the nightly selector against synthetic Actions responses."""
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class Nightly(unittest.TestCase):
    def select(self, event, seen):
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
    *commits*) printf '%040d\\n' 1 ;;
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
        env = dict(os.environ, EVENT=event, SEEN=str(seen), GITHUB_REPOSITORY='test/repo',
                   GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(directory / 'summary'),
                   PATH=str(directory) + ':' + os.environ['PATH'])
        subprocess.run(['bash', '-eo', 'pipefail', '-c', script], env=env, check=True)
        return output.read_text()

    def test_skip_package_only_and_use_previous_full_assembly(self):
        self.assertIn('candidate=21', self.select('schedule', 0))

    def test_only_successful_scheduled_revisions_are_skipped(self):
        self.assertEqual(self.select('schedule', 1), '')
        self.assertIn('candidate=21', self.select('workflow_dispatch', 1))
