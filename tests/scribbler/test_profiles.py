import base64
import hashlib
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

import box
import profiles
import report
import topology


class Profiles(unittest.TestCase):
    def setUp(self):
        self.plus = profiles.matrix('K2Plus', 'guest', 'solo')[0]
        self.version = dict(kernel_release='6.18', firmware_version='alpha', klipper='2',
                            config='3', zip_sha256='f' * 64)
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(self.directory))

    def test_nightly_identifies_source_and_keeps_missing_cases_red(self):
        rows = profiles.matrix('all', 'guest', 'lifecycle')
        self.assertEqual(len(rows), 3)
        with patch.dict(os.environ, NIGHTLY='a' * 40):
            summary, success = report.summarize(rows, self.directory)
        self.assertFalse(success)
        self.assertIn('a' * 40, summary)
        self.assertIn('native helper', summary)
        self.assertNotIn('candidate’s Klipper', summary)

    def test_matrix(self):
        rows = profiles.matrix('all', 'guest', 'all')
        self.assertEqual(len(rows), len({row['id'] for row in rows}))
        self.assertEqual(len(rows), 17)
        self.assertEqual(len(profiles.matrix('all', 'host', 'all')), 12)
        for key in profiles.CFS:
            self.assertEqual(sum(r['box'] == key for r in rows), 5)
        self.assertEqual(len(profiles.matrix('K2Pro', 'guest', 'solo')), 4)
        self.assertEqual({profiles.scenario(row) for row in rows}, {'standard'})
        for suite in ('solo', 'cfs'):
            for row in profiles.matrix('all', 'guest', suite):
                self.assertIn(row, rows)
        self.assertEqual([profiles.unit_count(row) for row in rows].count(4), 1)
        self.assertEqual([profiles.unit_count(row) for row in rows].count(2), 1)
        self.assertEqual([profiles.unit_count(row) for row in rows].count(1), 8)
        with self.assertRaises(ValueError):
            profiles.matrix('K2', 'guest', 'solo')

    def test_release_queue_prioritizes_multiple_units(self):
        rows = profiles.matrix('all', 'guest', 'all')
        self.assertEqual([profiles.unit_count(row) for row in rows[:2]], [4, 2])
        self.assertEqual({row['case'] for row in rows[-2:]}, {'small', 'zero'})

    def test_lifecycle_jobs_are_separate_and_use_real_firmware_profiles(self):
        rows = profiles.matrix('all', 'guest', 'lifecycle')
        self.assertEqual(sorted(map(profiles.scenario, rows)),
                         ['cfs-lifecycle', 'paused-cancel', 'runout-active-cancel'])
        for row in rows:
            standard = dict(row, id=row['id'].removesuffix('-lifecycle'))
            del standard['lifecycle']
            self.assertIn(standard, profiles.matrix('all', 'guest', 'all'))
            self.assertEqual(profiles.scenario(standard), 'standard')
            with patch.dict(os.environ, {row['main']: ''}):
                with self.assertRaisesRegex(ValueError, 'Missing or mismatched'):
                    profiles.images(row)
        with self.assertRaisesRegex(ValueError, 'ARM guest'):
            profiles.matrix('all', 'host', 'lifecycle')

    def test_wrong_or_missing_firmware(self):
        with patch.dict(os.environ, {'PLUS': ''}):
            with self.assertRaisesRegex(ValueError, 'mcu0_140'):
                profiles.images(self.plus)
        with patch.dict(os.environ, {'PLUS': 'QUJD'}):
            with self.assertRaisesRegex(ValueError, 'mismatched'):
                profiles.images(self.plus)

    def test_genuine_controller_inputs_fail_closed(self):
        plus = dict(self.plus, genuine=True)
        pro = dict(plus, model='K2Pro')
        alternate = dict(plus, extruder_variant='022')
        self.assertEqual(profiles.controller_inputs(plus),
                         {'MOTOR': 'MOTOR', 'BELT': 'BELT', 'RFID': 'RFID'})
        self.assertEqual(profiles.controller_inputs(pro), {'MOTOR': 'MOTOR', 'RFID': 'RFID'})
        self.assertEqual(profiles.controller_inputs(alternate)['MOTOR'], 'MOTOR')
        self.assertEqual(profiles.controller_inputs(alternate)['EXTRUDER'], 'MOTOR_022')
        self.assertFalse(profiles.controller_inputs(self.plus))
        with self.assertRaisesRegex(ValueError, 'Unsupported stock motor topology'):
            profiles.controller_inputs(dict(plus, extruder_variant='unknown'))
        with self.assertRaisesRegex(ValueError, 'Unsupported stock motor topology'):
            profiles.controller_inputs(dict(plus, motor_variant='022'))
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, 'Missing or mismatched stock MOTOR'):
                profiles.controller_images(plus)

    def test_genuine_controller_input_digests_and_selected_variant(self):
        data = {key: key.encode() * 20 for key in profiles.CONTROLLERS}
        inputs = {key: (key + '.bin', hashlib.sha256(raw).hexdigest())
                  for key, raw in data.items()}
        env = {}
        for key, raw in data.items():
            encoded = base64.b64encode(raw).decode()
            if key.startswith('MOTOR'):
                env.update({f'{key}_{i + 1}': encoded[i * 16:(i + 1) * 16]
                            for i in range(3)})
                env[key + '_4'] = encoded[48:]
            else:
                env[key] = encoded
        with patch.object(profiles, 'CONTROLLERS', inputs), patch.dict(os.environ, env, clear=True):
            for row, key in ((dict(self.plus, genuine=True), 'MOTOR'),
                             (dict(self.plus, genuine=True, extruder_variant='022'), 'MOTOR_022')):
                images = profiles.controller_images(row)
                self.assertEqual(images['MOTOR'].read_bytes(), data['MOTOR'])
                if key == 'MOTOR_022':
                    self.assertEqual(images['EXTRUDER'].read_bytes(), data[key])
                else:
                    self.assertNotIn('EXTRUDER', images)
                self.assertEqual(images['BELT'].read_bytes(), data['BELT'])
                self.assertEqual(images['RFID'].read_bytes(), data['RFID'])
            images['EXTRUDER'].write_bytes(data['MOTOR'])
            with self.assertRaisesRegex(ValueError, 'Mismatched stock MOTOR_022'):
                profiles.controller_images(row)

    def test_candidate_checks_both_layers(self):
        path = Path('k2-unlocked-vtest.zip')
        checksums = {name: hashlib.sha256(b'valid').hexdigest() for name in ['boot.img', 'rootfs.ext4']}
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('manifest.json', json.dumps({'files': checksums}))
            archive.writestr('boot.img', 'valid')
            archive.writestr('rootfs.ext4', 'bad')
        checksum = Path(str(path) + '.sha256')
        checksum.write_text('wrong')
        with self.assertRaisesRegex(ValueError, 'ZIP checksum'):
            profiles.unpack('.')
        checksum.write_text(hashlib.sha256(path.read_bytes()).hexdigest())
        with self.assertRaisesRegex(ValueError, 'rootfs.ext4'):
            profiles.unpack('.')

    def test_host_does_not_prove_kernel(self):
        control = profiles.matrix('K2Plus', 'host', 'solo')[0]
        output = ("Loaded MCU 'mcu'\nLoaded MCU 'nozzle_mcu'\nK2 STEP motors ready\nK2 STEP no CFS cold discovery\n"
                  "K2 STEP repeat production warmup cancel\nK2 STEP preparing guards\n"
                  "K2 STEP production homed and meshed\nK2 STEP same file restarted\n"
                  "K2 STEP active guards\nK2 STEP paused guards\nK2 STEP resumed motion\n"
                  "K2 STEP production complete\nK2 STEP paused by webhooks\n"
                  "K2 STEP external sensor runout paused\nK2 STEP external sensor replenished\n"
                  "K2 STEP active cancel\nK2 STEP restarted after active cancel\n")
        self.assertFalse(report.verify(control, output, self.version))
        self.assertIn('K2 EXIT 0', report.verify(self.plus, output, self.version))
        output += ('Machine model: Creality K2 Plus\nK2 GUEST 6.18\nK2 EXIT 0\n'
                   'k2-panel-enabled=gc9503cv_ue_480_800\n')
        self.assertFalse(report.verify(self.plus, output, self.version))
        nightly = next(row for row in profiles.matrix('K2Plus', 'guest', 'lifecycle')
                       if row['case'] == 'solo')
        self.assertFalse(report.verify(nightly, output, self.version))
        self.assertFalse(report.verify(self.plus, output.replace(
            'K2 STEP repeat production warmup cancel', ''), self.version))
        for missing in ("Loaded MCU 'mcu'", 'K2 STEP repeat production warmup cancel',
                        'K2 STEP production complete', 'K2 GUEST 6.18'):
            self.assertIn(missing, report.verify(nightly, output.replace(missing, ''), self.version))
        self.assertTrue(report.verify(dict(self.plus, case='zero'), output, self.version))
        cfs = profiles.matrix('K2Plus', 'guest', 'cfs')[0]
        self.assertIn('valid cold CFS topology evidence', report.verify(cfs, output, self.version))
        for row in profiles.matrix('all', 'guest', 'lifecycle'):
            missing = report.verify(row, '', self.version)
            self.assertIn('K2 STEP repeat production warmup cancel', missing)
            self.assertIn('K2 STEP resumed motion', missing)
            if row['box']:
                self.assertIn('K2 STEP tool-change guards', missing)

    def test_no_silent_green(self):
        rows = profiles.matrix('all', 'guest', 'solo')
        text, passed = report.summarize(rows, self.directory)
        self.assertFalse(passed)
        self.assertIn('120_G50', text)
        self.assertIn('Missing', text)
        for row in rows:
            result = dict(row, versions=self.version, passed=True, emulation_mode=profiles.PROTOCOL_MODEL)
            Path(row['id'] + '.json').write_text(json.dumps(result))
        text, passed = report.summarize(rows, self.directory)
        self.assertTrue(passed)
        self.assertIn('120_G32/003_000', text)
        self.assertIn('130_G30/021_000', text)
        result['versions']['klipper'] = 'mixed'
        Path(row['id'] + '.json').write_text(json.dumps(result))
        self.assertFalse(report.summarize(rows, self.directory)[1])

    def test_preload_is_not_a_change(self):
        row = profiles.matrix('K2Plus', 'guest', 'cfs')[0]
        result = dict(row, versions=self.version, passed=True, emulation_mode=profiles.PROTOCOL_MODEL,
                      topology=topology.evidence(1, {'1': topology.unit_uid(0)}))
        path = Path(row['id'] + '.json')
        for slots, expected in [([0, 1], False), (report.CFS_TRACE, True)]:
            Path('toolhead.tsv').write_text(''.join(f'5 {slot} 7 0 0.0\n' for slot in slots))
            result['trace'] = box.evidence()
            path.write_text(json.dumps(result))
            self.assertEqual(report.summarize([row], self.directory)[1], expected)

    def test_binary_toolhead_trace(self):
        import struct
        previous = None
        for slot in (0, 1, 1, 0, 2):
            Path('world.cfs').write_bytes(struct.pack('<6Id', 22, slot, 5, 0, 0, 0, 12.0))
            previous = box.observe(previous)
        Path('boxconsole').write_bytes(b'feed extruder timeout!\n' * 2)
        self.assertEqual(box.evidence(), dict(slots=[0, 1, 0, 2], strokes=0, feed_timeouts=2))

    def test_package_guest_has_no_release_slot(self):
        path = Path('klipper-guest.zip')
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('manifest.json', '{}')
            archive.writestr('boot.img', 'kernel')
            archive.writestr('installed.tar', 'packages')
        Path(str(path) + '.sha256').write_text(hashlib.sha256(path.read_bytes()).hexdigest())
        profiles.unpack('.', package_only=True)
        self.assertEqual(Path('installed.tar').read_text(), 'packages')
        self.assertFalse(Path('rootfs.ext4').exists())

    def test_package_guest_stages_same_lifecycle_fixtures(self):
        import io
        import subprocess
        import tarfile
        source = Path(__file__).resolve().parent
        with tarfile.open('installed.tar', 'w') as archive:
            for name in ('./bin', './lib', './etc', './sbin', './usr/lib'):
                entry = tarfile.TarInfo(name)
                entry.type = tarfile.DIRTYPE
                archive.addfile(entry)
            entry = tarfile.TarInfo('./usr/bin/python3')
            entry.size = 1
            archive.addfile(entry, io.BytesIO(b'x'))
        pinned = Path('fork/tools/k2-klipper')
        pinned.mkdir(parents=True)
        (pinned / 'run.py').write_text('# verified runner')
        Path('commands').mkdir()
        for name in ('arm-linux-gnueabihf-as', 'arm-linux-gnueabihf-objcopy', 'cc'):
            tool = Path('commands') / name
            tool.write_text('#!/bin/sh\nexit 1\n')
            tool.chmod(0o755)
        env = dict(os.environ, PATH=str(Path('commands').resolve()) + ':' + os.environ['PATH'])
        subprocess.run(['bash', str(source / 'prepare.sh')], env=env, check=True)
        staged = Path('root/tools/probe')
        self.assertEqual((staged / 'exercise.py').read_bytes(), (source / 'exercise.py').read_bytes())
        self.assertEqual((staged / 'topology.py').read_bytes(), (source / 'topology.py').read_bytes())
        for fixture in (source / 'fixtures').glob('*.gcode'):
            self.assertEqual((staged / 'fixtures' / fixture.name).read_bytes(), fixture.read_bytes())

    def test_package_uses_verified_kernel(self):
        import io
        import sys
        import tarfile
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[2] / 'packaging'), *sys.path]):
            import package_guest
            from verify_trial_inputs import APK_REPOSITORIES
        artifacts = Path('artifacts')
        artifacts.mkdir()
        kernel = artifacts / 'kernel'
        meta = dict(boot_image='test.img', model='shared', module_release='6.18',
                    files={'test.img': hashlib.sha256(b'kernel').hexdigest()})
        with tarfile.open(kernel, 'w') as archive:
            for name, data in [('test.img', b'kernel'), ('manifest.json', json.dumps(meta).encode())]:
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
        inputs = {}
        for role, repo in APK_REPOSITORIES.items():
            path = artifacts / role
            if role != 'kernel':
                path.write_bytes(b'payload')
            inputs[role] = dict(repository='owner/' + repo, branch='develop', filename=role,
                                revision='a' * 40, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        Path('inputs.json').write_text(json.dumps(dict(schema=2, artifacts=inputs)))
        Path('package-check.tar').write_bytes(b'installed')
        package_guest.package(Path('.'), Path('klipper-guest.zip'))
        profiles.unpack('.', package_only=True)
        self.assertEqual(Path('boot.img').read_bytes(), b'kernel')
        self.assertEqual(Path('installed.tar').read_bytes(), b'installed')
        kernel.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'digest differs'):
            package_guest.package(Path('.'), Path('different.zip'))


class ReleaseAndNightly(unittest.TestCase):
    def test_release_keeps_every_pairing_and_both_motor_controls(self):
        full = profiles.matrix('all', 'guest', 'all')
        release = profiles.matrix('all', 'guest', 'smoke')
        self.assertEqual([r['id'] for r in release], [r['id'] for r in full])
        self.assertEqual([profiles.unit_count(r) for r in release],
                         [profiles.unit_count(r) for r in full])
        for row in release:
            if row['case'] in ('small', 'zero'):
                self.assertIn(row, full)
            else:
                self.assertEqual(profiles.scenario(row), 'smoke')
                self.assertIn('K2 STEP saved mesh reused',
                              report.verify(row, '', {'kernel_release': 'test'}))
        self.assertEqual(profiles.matrix('all', 'guest', 'smoke-solo'),
                         [r for r in release if r['case'] == 'solo'])

    def test_nightly_runs_full_profiles_including_interruptions(self):
        rows = profiles.matrix('all', 'guest', 'nightly')
        ordinary = [row for row in rows if not row.get('fault')]
        faults = [row for row in rows if row.get('fault')]
        self.assertEqual(len({r['id'] for r in ordinary}), 25)
        self.assertTrue(all(row['genuine'] for row in rows))
        alternate = [row for row in ordinary if row.get('extruder_variant') == '022']
        self.assertEqual(len(alternate), 2)
        self.assertEqual({row['model'] for row in alternate}, {'K2Plus', 'K2Pro'})
        self.assertEqual({row['case'] for row in alternate}, {'cfs'})
        self.assertNotIn('smoke', {profiles.scenario(r) for r in ordinary})
        regular_faults = profiles.matrix('all', 'guest', 'bus-faults')
        self.assertEqual(len(regular_faults), 17)
        self.assertTrue(all(not row.get('genuine') for row in regular_faults))
        self.assertEqual(faults, profiles.fault_matrix('all', 'guest', genuine=True))
        self.assertEqual({row['id'] for row in faults} - {row['id'] for row in regular_faults},
                         {row['id'] for row in faults if row['fault'].startswith('active-motor-') or row['fault'] == 'startup-owner-loss'})
        self.assertEqual(len(rows), len({r['id'] for r in rows}))
        self.assertTrue(all(profiles.unit_count(row) == 1 for row in faults))
        self.assertEqual({'K2Plus', 'K2Pro'}, {row['model'] for row in faults})
        for suite in ('all', 'lifecycle'):
            for row in profiles.matrix('all', 'guest', suite):
                self.assertIn(dict(row, genuine=True), rows)

    def test_mode_plans_are_explicit_and_fail_closed(self):
        for suite in ('solo', 'cfs', 'all', 'smoke', 'smoke-solo', 'bus-faults'):
            modeled = profiles.planned_matrix('all', 'guest', suite, '', profiles.PROTOCOL_MODEL)
            self.assertTrue(all(profiles.emulation_mode(r) == profiles.PROTOCOL_MODEL for r in modeled))
            self.assertTrue(all(not profiles.controller_inputs(r) for r in modeled))
        rows = profiles.planned_matrix('all', 'guest', 'nightly', 'a' * 40, profiles.GENUINE_STOCK)
        self.assertEqual(len(rows), 46)
        self.assertTrue(all(profiles.emulation_mode(r) == profiles.GENUINE_STOCK for r in rows))
        for engine, suite, revision, mode in (
                ('guest', 'nightly', '', profiles.PROTOCOL_MODEL),
                ('guest', 'nightly', '', profiles.GENUINE_STOCK),
                ('guest', 'nightly', 'a' * 40, profiles.PROTOCOL_MODEL),
                ('guest', 'smoke', 'a' * 40, profiles.GENUINE_STOCK),
                ('guest', 'bus-faults', 'a' * 40, profiles.GENUINE_STOCK),
                ('guest', 'nightly', 'bad', profiles.GENUINE_STOCK),
                ('host', 'nightly', 'a' * 40, profiles.GENUINE_STOCK)):
            with self.subTest(suite=suite, mode=mode), self.assertRaises(ValueError):
                profiles.planned_matrix('all', engine, suite, revision, mode)
        with patch.dict(os.environ, {'SCRIBBLER_EMULATION_MODE': profiles.GENUINE_STOCK}):
            with self.assertRaisesRegex(ValueError, 'required emulation mode'):
                profiles.verify_row_mode(dict(rows[0], genuine=False))

    def test_host_cannot_claim_saved_mesh_coverage(self):
        with self.assertRaises(ValueError):
            profiles.matrix('all', 'host', 'smoke')
