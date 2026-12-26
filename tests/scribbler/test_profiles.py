import hashlib
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

import profiles
import report


class Profiles(unittest.TestCase):
    def setUp(self):
        self.plus = profiles.matrix('K2Plus', 'guest', 'solo')[0]
        self.version = dict(kernel_release='6.18', firmware_version='alpha', klipper='2',
                            config='3', zip_sha256='f' * 64)
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(self.directory))

    def test_matrix(self):
        rows = profiles.matrix('all', 'guest', 'all')
        self.assertEqual(len(rows), len({row['id'] for row in rows}))
        self.assertEqual(len(rows), 12)
        active = list(filter(profiles.supported, rows))
        self.assertEqual(len(active), 6)
        self.assertEqual({row['case'] for row in active}, {'small', 'zero', 'solo', 'cfs'})
        self.assertFalse(any('50' in row['id'] for row in active))
        for row in rows:
            if not profiles.supported(row):
                with self.assertRaisesRegex(ValueError, 'Unsupported'):
                    profiles.images(row)
        with self.assertRaises(ValueError):
            profiles.matrix('K2', 'guest', 'solo')

    def test_wrong_or_missing_firmware(self):
        with patch.dict(os.environ, {'PLUS': ''}):
            with self.assertRaisesRegex(ValueError, 'mcu0_140'):
                profiles.images(self.plus)
        with patch.dict(os.environ, {'PLUS': 'QUJD'}):
            with self.assertRaisesRegex(ValueError, 'mismatched'):
                profiles.images(self.plus)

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
        output = ("Loaded MCU 'mcu'\nLoaded MCU 'nozzle_mcu'\nK2 STEP motors ready\nK2 STEP homed\n"
                  "K2 STEP repeat warmup cancel\nK2 STEP paused\nK2 STEP resumed motion\nK2 STEP cancelled\n")
        self.assertFalse(report.verify(control, output, self.version))
        self.assertIn('K2 EXIT 0', report.verify(self.plus, output, self.version))
        output += ('Machine model: Creality K2 Plus\nK2 GUEST 6.18\nK2 EXIT 0\n'
                   'k2-panel-enabled=gc9503cv_ue_480_800\n')
        self.assertFalse(report.verify(self.plus, output, self.version))
        for missing in ("Loaded MCU 'mcu'", 'K2 STEP repeat warmup cancel',
                        'K2 STEP cancelled', 'K2 GUEST 6.18'):
            self.assertIn(missing, report.verify(self.plus, output.replace(missing, ''), self.version))
        for case in ('zero', 'cfs'):
            self.assertTrue(report.verify(dict(self.plus, case=case), output, self.version))

    def test_no_silent_green(self):
        rows = profiles.matrix('all', 'guest', 'solo')
        text, passed = report.summarize(rows, self.directory)
        self.assertFalse(passed)
        self.assertIn('GD32F502 unavailable', text)
        self.assertIn('Missing', text)
        for row in filter(profiles.supported, rows):
            result = dict(row, versions=self.version, passed=True)
            Path(row['id'] + '.json').write_text(json.dumps(result))
        text, passed = report.summarize(rows, self.directory)
        self.assertTrue(passed)
        self.assertIn('mcu0_120_G32-mcu0_003_000', text)
        self.assertIn('noz0_130_G30-noz0_021_000', text)
        result['versions']['klipper'] = 'mixed'
        Path(row['id'] + '.json').write_text(json.dumps(result))
        self.assertFalse(report.summarize(rows, self.directory)[1])
