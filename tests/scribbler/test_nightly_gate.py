"""Effective source, genuine weekly scheduling and genuine history controls."""
from datetime import datetime, timedelta, timezone
import unittest

import nightly_gate as gate


NOW = datetime(2027, 1, 2, tzinfo=timezone.utc)
OLD = 'a' * 64
NEW = 'b' * 64


def item(path, sha='a' * 40):
    return dict(path=path, sha=sha, type='blob', mode='100644')


def source(repo, extra=()):
    required = {
        gate.BUS: ('Makefile', 'src/main.c', 'src/ipc.c', 'src/protocol.c'),
        gate.POLICY: ('openrc/k2-hardware-bus/init', 'services/k2-hardware-bus/readiness-v1.conf',
                      'services/k2-hardware-bus/recovery-v1.conf'),
        gate.KLIPPER: ('klippy/extras/k2_hardware_bus_client.py', 'klippy/extras/serial_485.py',
                       'klippy/extras/motor_control.py', 'klippy/extras/box.py',
                       'klippy/extras/box_protocol.py'),
    }
    return dict(truncated=False, tree=[item(path) for path in required[repo]] + list(extra))


def prior(signature=OLD, age=1, kind='attempted'):
    return dict(fingerprint=signature, timestamp=(NOW - timedelta(days=age)).isoformat(),
                status=kind)


class EffectiveInputs(unittest.TestCase):
    def test_relevant_content_changes_only(self):
        repos = (gate.BUS, gate.POLICY, gate.KLIPPER)
        base = {repo: gate.selected_blobs(repo, source(repo)) for repo in repos}
        fingerprint = gate.fingerprint(base)
        for repo, path in (
                (gate.BUS, 'src/protocol.c'),
                (gate.POLICY, 'services/k2-hardware-bus/recovery-v1.conf'),
                (gate.KLIPPER, 'klippy/extras/k2_hardware_bus_client.py'),
                (gate.KLIPPER, 'klippy/extras/motor_control.py'),
                (gate.KLIPPER, 'klippy/extras/box_protocol.py')):
            tree = source(repo)
            next(x for x in tree['tree'] if x['path'] == path)['sha'] = 'b' * 40
            self.assertNotEqual(gate.fingerprint(dict(base, **{repo: gate.selected_blobs(repo, tree)})),
                                fingerprint, path)
        for repo, path in (
                (gate.BUS, 'README.md'), (gate.BUS, 'docs/ipc.md'),
                (gate.BUS, 'tests/test_protocol.c'), (gate.POLICY, 'services/k2-network/main.go'),
                (gate.POLICY, 'services/k2-system/hardware_bus_services.go'),
                (gate.KLIPPER, 'docs/HardwareBus.md'),
                (gate.KLIPPER, 'config/printer.cfg'),
                (gate.KLIPPER, 'klippy/extras/display_status.py'),
                (gate.KLIPPER, 'klippy/extras/print_watch.py'),
                (gate.KLIPPER, 'klippy/extras/box_gcode.py')):
            tree = source(repo, (item(path, 'b' * 40),))
            self.assertEqual(gate.fingerprint(dict(base, **{repo: gate.selected_blobs(repo, tree)})),
                             fingerprint, path)
        for repo, path in (
                (gate.BUS, 'src/new_protocol.c'),
                (gate.KLIPPER, 'klippy/extras/k2_hardware_bus_new.py'),
                (gate.KLIPPER, 'klippy/extras/box_change.py'),
                (gate.KLIPPER, 'klippy/extras/z_align.py'),
                (gate.POLICY, 'services/k2-hardware-bus/new-policy.conf')):
            tree = source(repo, (item(path, 'b' * 40),))
            self.assertNotEqual(gate.fingerprint(dict(base, **{repo: gate.selected_blobs(repo, tree)})),
                                fingerprint, path)
        with self.assertRaises(ValueError):
            gate.selected_blobs(gate.BUS, dict(truncated=True, tree=[]))
        with self.assertRaises(ValueError):
            gate.selected_blobs(gate.BUS, dict(truncated=False, tree=[]))

    def test_candidate_source_identity_rejects_mismatch(self):
        candidate = {'components': {'bus': dict(repository=gate.BUS, source_commit='a' * 40)}}
        self.assertEqual(gate.component_source(candidate, 'bus', gate.BUS), 'a' * 40)
        candidate['components']['bus']['selected_source_commit'] = 'b' * 40
        with self.assertRaises(ValueError):
            gate.component_source(candidate, 'bus', gate.BUS)


class Scheduling(unittest.TestCase):
    def run_gate(self, current=OLD, attempt=None, qualified=None, event='schedule', problem=None):
        return gate.decide(event, current, attempt, qualified, NOW, problem)

    def test_initial_manual_and_relevant_change(self):
        self.assertTrue(self.run_gate()[0])
        self.assertTrue(self.run_gate(event='workflow_dispatch', attempt=prior(), qualified=prior(kind='qualified'))[0])
        self.assertTrue(self.run_gate(NEW, prior(), prior(kind='qualified'))[0])
        # Revert from previously failed relevant source to old qualified
        # source is also an effective change from the last attempt.
        self.assertTrue(self.run_gate(OLD, prior(NEW), prior(OLD, 2, 'qualified'))[0])

    def test_weekly_boundary_and_unchanged_skip(self):
        q = prior(age=7 - 1 / 86400, kind='qualified')
        self.assertFalse(self.run_gate(OLD, prior(age=7), q)[0])
        self.assertTrue(self.run_gate(OLD, prior(age=7), prior(age=7, kind='qualified'))[0])
        self.assertTrue(self.run_gate(OLD, None, prior(age=7, kind='qualified'))[0])

    def test_failed_partial_not_qualification_but_retry_cadence(self):
        failed = prior(age=1)
        run, reason = self.run_gate(OLD, failed, None)
        self.assertFalse(run)
        self.assertIn('overdue', reason)
        self.assertIn('not qualified', self.run_gate(OLD, failed, prior(age=2, kind='qualified'))[1])
        run, reason = self.run_gate(OLD, failed, prior(age=8, kind='qualified'))
        self.assertFalse(run)
        self.assertIn('overdue', reason)
        run, reason = self.run_gate(OLD, prior(OLD, 1), prior(NEW, 2, 'qualified'))
        self.assertFalse(run)
        self.assertIn('not qualified', reason)
        self.assertTrue(self.run_gate(OLD, prior(age=7), None)[0])
        self.assertTrue(self.run_gate(NEW, failed, None)[0])
        self.assertTrue(self.run_gate(OLD, failed, None, 'workflow_dispatch')[0])

    def test_missing_malformed_history_fails_safe_without_daily_same_failure(self):
        self.assertTrue(self.run_gate(problem='invalid attempt record')[0])
        self.assertFalse(self.run_gate(attempt=prior(), problem='qualification malformed')[0])
        self.assertTrue(self.run_gate(attempt=prior(age=7), problem='qualification malformed')[0])


class HistoryIdentity(unittest.TestCase):
    def record(self):
        groups = {repo: gate.selected_blobs(repo, source(repo))
                  for repo in (gate.BUS, gate.POLICY, gate.KLIPPER)}
        run = dict(id=11, run_attempt=1, created_at=(NOW - timedelta(days=2)).isoformat(),
                   status='completed', conclusion='success')
        artifact = dict(name='genuine-nightly-qualified-11-1')
        record = dict(schema=1, mode=gate.MODE, run_id=11, run_attempt=1,
                      timestamp=(NOW - timedelta(days=1)).isoformat(),
                      fingerprint=gate.fingerprint(groups), status='qualified', row_count=42, suite='nightly', model='all',
                      row_ids=[f'row-{i}' for i in range(42)], validate_result='success',
                      validated_rows=42, scribbler_revision='b' * 40, candidate_zip_sha256='a' * 64,
                      hardware_bus_sha256='b' * 64, host_contracts_sha256='c' * 64,
                      provenance=dict(relevant_blobs=groups,
                                      sources={repo: 'a' * 40 for repo in groups},
                                      assembly_commit='a' * 40, candidate=23, candidate_artifact=123))
        return record, run, artifact

    def test_qualified_record_binds_full_completed_workflow(self):
        record, run, artifact = self.record()
        self.assertEqual(gate.record_valid(record, run, artifact, NOW), record)
        for changed in (dict(row_count=41), dict(validated_rows=41), dict(status='incomplete'),
                        dict(fingerprint=OLD), dict(run_id=12), dict(run_attempt=2),
                        dict(timestamp=(NOW + timedelta(seconds=1)).isoformat())):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                gate.record_valid(dict(record, **changed), run, artifact, NOW)
        with self.assertRaises(ValueError):
            gate.record_valid(record, dict(run, conclusion='failure'), artifact, NOW)
        with self.assertRaises(ValueError):
            gate.record_valid(record, run, dict(name='genuine-nightly-decision-11-1'), NOW)


class FullQualification(unittest.TestCase):
    def test_only_exact_all_row_proofs_qualify(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import json
        import profiles
        rows = profiles.matrix('all', 'guest', 'nightly')
        record = dict(suite='nightly', model='all', row_count=len(rows),
                      row_ids=[r['id'] for r in rows])
        with (TemporaryDirectory() as name, patch('controller_evidence.verified', return_value=True),
                patch('report.startup_result_verified', return_value=True)):
            folder = Path(name)
            for row in rows:
                from nightly_groups import PRODUCERS, NO_MESH_FAULTS
                mesh = {}
                if row['id'] in PRODUCERS.values() or row.get('refill') or (row.get('fault') and row['fault'] not in NO_MESH_FAULTS):
                    producer = row['id'] in PRODUCERS.values()
                    marker = dict(bounds=[[135,135],[197,165] if row.get('refill') else [177,157]],counts=[4,4])
                    count = 2 if row.get('fault') in ('standby-crc','standby-mdly') else 1
                    digest = 'c' if row['main']=='PLUS' else 'd'
                    mesh = dict(role='producer' if producer else 'adaptive', fingerprint=digest*64,
                                serial_sha256=digest*64,profile_sha256=digest*64,
                                proofs=[] if producer else [marker]*count)
                (folder / (row['id'] + '.json')).write_text(json.dumps(
                    dict(row, passed=True, emulation_mode=gate.MODE, scribbler_revision='a' * 40,
                         measured_mesh=mesh, refill_receipt=__import__('test_refill_case').sample_receipt() if row.get('refill') else {},
                         versions={'zip_sha256': 'a' * 64}, hardware_bus={'sha256': 'b' * 64},
                         trace=dict(slots=[0], strokes=0, feed_timeouts=0),
                         stock_controllers=dict(scope='startup-identity-no-motion-only'))))
            with self.assertRaisesRegex(ValueError, 'historical coverage incomplete'):
                gate.complete_proof(record, folder)
            with patch('nightly_coverage.required_gaps', return_value=[]):
                self.assertEqual(gate.complete_proof(record, folder),
                                 dict(validated_rows=46, scribbler_revision='a' * 40,
                                      candidate_zip_sha256='a' * 64, hardware_bus_sha256='b' * 64))
            last = folder / (rows[-1]['id'] + '.json')
            previous = json.loads(last.read_text())
            for change in (dict(passed=False), dict(emulation_mode='protocol-model'),
                           dict(scribbler_revision='b' * 40), dict(genuine=False),
                           dict(versions={'zip_sha256': 'c' * 64}),
                           dict(hardware_bus={'sha256': 'd' * 64})):
                last.write_text(json.dumps(dict(previous, **change)))
                with self.assertRaises(ValueError):
                    gate.complete_proof(record, folder)
            last.unlink()
            with self.assertRaises(ValueError):
                gate.complete_proof(record, folder)


class HistorySelection(unittest.TestCase):
    def test_newest_exact_attempt_and_malformed_qualification(self):
        import json
        from pathlib import Path
        from unittest.mock import patch
        base, run, _ = HistoryIdentity().record()
        run.update(path=gate.WORKFLOW, head_branch='main',
                   updated_at=(NOW - timedelta(hours=5)).isoformat())
        newer_attempt = dict(base, status='attempted',
                             timestamp=(NOW - timedelta(hours=8)).isoformat())
        malformed_qualification = dict(base, status='qualified', validated_rows=41,
                                       timestamp=(NOW - timedelta(hours=7)).isoformat())
        artifacts = [
            dict(id=1, name='genuine-nightly-attempt-11-1', expired=False,
                 created_at=(NOW - timedelta(hours=8)).isoformat()),
            dict(id=2, name='genuine-nightly-qualified-11-1', expired=False,
                 created_at=(NOW - timedelta(hours=7)).isoformat()),
            dict(id=3, name='genuine-nightly-decision-11-1', expired=False,
                 created_at=(NOW - timedelta(hours=6)).isoformat())]
        def items(endpoint, field):
            return [run] if field == 'workflow_runs' else artifacts

        def download(args, **_):
            name = args[args.index('--name') + 1]
            out = Path(args[args.index('--dir') + 1])
            out.mkdir()
            payload = newer_attempt if 'attempt' in name else malformed_qualification
            (out / 'nightly-record.json').write_text(json.dumps(payload))

        with patch.object(gate, 'gh_items', side_effect=items), \
                patch.object(gate.subprocess, 'run', side_effect=download) as downloads:
            attempted, qualified, problem = gate.history('test/repo', NOW, 99)
        self.assertEqual(attempted, json.loads(json.dumps(newer_attempt)))
        self.assertIsNone(qualified)
        self.assertIn('qualified:', problem)
        self.assertEqual(downloads.call_count, 2)  # skipped decision is not a full attempt
        run, reason = gate.decide('schedule', attempted['fingerprint'], attempted, qualified, NOW, problem)
        self.assertFalse(run)
        self.assertIn('overdue', reason)


class ManualDiagnostic(unittest.TestCase):
    def test_manual_same_repo_exact_head_only(self):
        from unittest.mock import patch
        sha = 'a'*40
        data = {'state':'open','head':{'sha':sha,'repo':{'full_name':'carmanspb/scribbler'}},
                'base':{'repo':{'full_name':'carmanspb/scribbler'}}}
        with patch.object(gate,'gh_json',return_value=data):
            self.assertEqual(gate.diagnostic_ref('workflow_dispatch',sha,'32'),sha)
            self.assertEqual(gate.diagnostic_ref('schedule','',''),'')
            for event,s,n in [('schedule',sha,'32'),('workflow_dispatch','develop','32'),
                              ('workflow_dispatch',sha,''),('workflow_dispatch','b'*40,'32')]:
                with self.assertRaises(ValueError):
                    gate.diagnostic_ref(event,s,n)
        with patch.object(gate,'gh_json',return_value=dict(data,head={'sha':sha,'repo':{'full_name':'fork/scribbler'}})):
            with self.assertRaises(ValueError):
                gate.diagnostic_ref('workflow_dispatch',sha,'32')
