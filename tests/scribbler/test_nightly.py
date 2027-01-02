"""Run the nightly selector against synthetic Actions responses."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class Nightly(unittest.TestCase):
    def select(self, full=True):
        workflows = Path(__file__).resolve().parents[2] / '.github/workflows'
        workflow = (workflows / 'nightly-klipper.yml').read_text()
        script = textwrap.dedent(workflow.split('        run: |\n', 1)[1].split('\n      - uses: actions/upload-artifact', 1)[0])
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        output = directory / 'outputs'
        output.touch()
        # Run 22 is package-only, run 21 full. Stub the independently tested
        # source/history gate to verify the workflow passes the exact selection.
        fake = directory / 'gh'
        fake.write_text("""#!/bin/bash
case "$*" in
    *commits*) echo "$REVISION" ;;
    *head_sha*) echo "$ASSEMBLY" ;;
    *release-candidate.json*) echo '{"selected":"candidate"}' ;;
    *firmware-candidate*) printf '21\\t123\\n22\\t456\\n' ;;
    *runs/22/jobs*) ;;
    *runs/21/jobs*) if [[ "$FULL" == yes ]]; then echo 'Assemble and validate firmware'; fi ;;
    *runs/22*) echo 22 ;;
    *runs/21*) echo 21 ;;
    *) exit 1 ;;
esac
""")
        fake.chmod(0o700)
        python = directory / 'python3'
        python.write_text("""#!/bin/bash
[[ "$1" == tests/scribbler/nightly_gate.py && "$2" == select ]]
[[ "$3" == 21 && "$4" == 123 && "$5" == "$ASSEMBLY" && "$6" == "$REVISION" ]]
[[ "$(cat "$7")" == '{"selected":"candidate"}' ]]
echo "candidate=$3" >> "$GITHUB_OUTPUT"
echo "revision=$6" >> "$GITHUB_OUTPUT"
""")
        python.chmod(0o700)
        env = dict(os.environ, REVISION='a' * 40, ASSEMBLY='b' * 40, HARNESS='c' * 64,
                   FULL='yes' if full else 'no', GITHUB_REPOSITORY='test/repo',
                   GITHUB_OUTPUT=str(output), PATH=str(directory) + ':' + os.environ['PATH'])
        subprocess.run(['bash', '-eo', 'pipefail', '-c', script], cwd=directory, env=env, check=True)
        return output.read_text()

    def test_skip_package_only_and_use_previous_full_assembly(self):
        output = self.select()
        self.assertIn('candidate=21', output)
        self.assertIn('revision=' + 'a' * 40, output)

    def test_missing_full_assembly_fails(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.select(full=False)


class EmulationWorkflowSeparation(unittest.TestCase):
    def test_regular_mode_and_nightly_fanout(self):
        root = Path(__file__).resolve().parents[2] / '.github' / 'workflows'
        workflow = (root / 'scribbler-klipper.yml').read_text()
        nightly = (root / 'nightly-klipper.yml').read_text()
        release = (root / 'assemble-candidate.yml').read_text()
        self.assertIn('emulation-mode: {type: string, default: protocol-model}', workflow)
        self.assertIn('emulation-mode: genuine-stock', nightly)
        self.assertIn("if: needs.select.outputs.run == 'true'", nightly)
        self.assertIn('candidate-artifact-id: ${{ needs.select.outputs.candidate-artifact }}', nightly)
        self.assertIn('genuine-nightly-selection', nightly)
        self.assertIn('report-unqualified:', nightly)
        self.assertNotIn('emulation-mode:', release)
        self.assertIn('profiles.py plan "$MODEL" "$ENGINE" "$SUITE" "$NIGHTLY" "$MODE"', workflow)
        self.assertIn('SCRIBBLER_EMULATION_MODE: ${{ needs.plan.outputs.mode }}', workflow)
        self.assertIn('fail-fast: false', workflow)
        self.assertIn("(inputs.package-only || inputs.engine == 'host') && 5 || 17", workflow)
        self.assertIn("'scribbler-genuine-nightly' || 'scribbler-integration'", workflow)
        self.assertIn('needs: [plan, build]', workflow)
        self.assertIn('needs: [plan, build, test, genuine-ordinary,', workflow)
        self.assertIn("if: needs.plan.outputs.genuine != 'true'", workflow)
        self.assertIn('needs: [plan, build, genuine-plus-calibration]', workflow)
        self.assertIn('needs: [plan, build, genuine-pro-calibration]', workflow)
        case = (root / 'scribbler-genuine-case.yml').read_text()
        self.assertIn('if: always() && inputs.calibration-producer', case)
        self.assertIn('calibration-${{ fromJSON(inputs.row).id }}', case)
        self.assertIn('name: ${{ inputs.calibration-artifact }}', case)
        self.assertIn('timeout-minutes: 350', case)
        self.assertIn('timeout-minutes: 340', case)
        self.assertIn("SCRIBBLER_GENUINE_WALL_SECONDS: '19200'", case)
        self.assertIn('timeout-minutes: 75', workflow)
        self.assertIn('timeout-minutes: 63', workflow)
        self.assertIn("if: needs.plan.outputs.genuine == 'true'", workflow)
        self.assertIn('artifact-ids: ${{ inputs.candidate-artifact-id }}', case)
        self.assertIn('fromJSON(inputs.row).genuine && secrets.K2_MOTOR_1', case)
        self.assertIn("format('evidence-genuine-stock-{0}'", case)
        self.assertNotIn('max-parallel:', case)
        self.assertNotIn('max-parallel:', workflow.split('  genuine-ordinary:', 1)[1])
