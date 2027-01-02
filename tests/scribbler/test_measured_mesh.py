import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import measured_mesh as mesh


class MeasuredMeshTest(unittest.TestCase):
    def setUp(self):
        self.settings = dict(mesh_min=[5, 5], mesh_max=[345, 345], probe_count=[11, 11],
                             algorithm='bicubic', adaptive_margin=5)
        self.before = dict(profiles={}, profile_name='', probed_matrix=[[]])
        params = dict(min_x=5, min_y=5, max_x=345, max_y=345, x_count=11, y_count=11,
                      mesh_x_pps=2, mesh_y_pps=2, algo='bicubic', tension=.2)
        self.profile = dict(mesh_params=params, points=[[x / 1000 for x in range(11)] for _ in range(11)])
        self.after = dict(profiles={'default': self.profile}, profile_name='default',
                          probed_matrix=self.profile['points'], mesh_min=[5,5], mesh_max=[345,345])

    def test_measured_profile_and_provenance(self):
        profile = mesh.capture(self.before, self.after, self.settings)
        self.assertEqual(profile, self.profile)
        self.assertIn('x_count: 11', mesh.profile_text(profile))
        self.assertNotEqual(mesh.fingerprint({'fixture': 'a'}), mesh.fingerprint({'fixture': 'b'}))

    def test_reject_preexisting_or_mismatch(self):
        for before, after in ((self.after, self.after), (self.before, dict(self.after, probed_matrix=[[0]]))):
            with self.assertRaises(ValueError):
                mesh.capture(before, after, self.settings)
        bad = copy.deepcopy(self.after)
        bad['profiles']['default']['points'][0][0] = float('nan')
        with self.assertRaises(ValueError):
            mesh.capture(self.before, bad, self.settings)

    def test_adaptive_probes_actual_footprint_without_replacing_default(self):
        state = dict(profiles={'default': self.profile}, mesh_min=[135,135], mesh_max=[177,157],
                     probed_matrix=[[0.] * 4 for _ in range(4)])
        result = mesh.verify_adaptive(state, self.settings, [140,140], [172,152], self.profile)
        self.assertEqual(result['counts'], [4,4])
        for bad in (dict(state, probed_matrix=self.profile['points']), dict(state, mesh_max=[160,157]),
                    dict(state, profiles={})):
            with self.assertRaises(ValueError):
                mesh.verify_adaptive(bad, self.settings, [140,140], [172,152], self.profile)

    def test_log_profile_requires_every_measured_coordinate(self):
        p = self.profile
        generated = ['bed_mesh: generated points']
        contact = []
        for y in range(11):
            for x in (range(11) if y % 2 == 0 else reversed(range(11))):
                xx, yy = 5 + 34*x, 5+34*y
                generated.append(f'{len(contact)} | ({xx}, {yy}) | ({xx}, {yy})')
                contact.append(f'probe: at {xx},{yy} bed will contact at z={p["points"][y][x]}')
        lines = generated[:51] + contact + [
            'bed_mesh: setting zero reference at (5.0, 5.0, 0.0)', 'Mesh Bed Leveling Complete',
            'save_config: set [bed_mesh default] version = 1',
            'save_config: set [bed_mesh default] points = ',
        ]
        lines.extend(', '.join(map(str, row)) for row in p['points'])
        lines.extend(f'save_config: set [bed_mesh default] {k} = {v}' for k,v in p['mesh_params'].items())
        lines.append('Bed Mesh state has been saved to profile [default]')
        result = mesh.parse_logged_profile('\n'.join(lines))
        self.assertEqual(result['probe_count'],121)
        self.assertEqual(result['max_abs_error'],0.)
        for bad in ('\n'.join(lines).replace(contact[-1]+'\n',''),
                    '\n'.join(lines).replace(contact[-1],contact[-2]),
                    '\n'.join(lines).replace(contact[-1],contact[-1].replace('0.01','0.21'))):
            with self.assertRaises(ValueError):
                mesh.parse_logged_profile(bad)

    def test_observer_lineage_rejects_unapproved_audit_and_other_fixture(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            receipt_path = root/'measured-mesh-receipt.json'
            original_path = root/'original-measured-mesh-receipt.json'
            original_path.write_text('{}')
            (root/'audit.json').write_text('{}')
            (root/'audited-source.patch').write_text('patch')
            lineage = dict(audit_sha256=mesh.sha(root/'audit.json'),
                           original_receipt_sha256=mesh.sha(original_path),
                           source_patch_sha256=mesh.sha(root/'audited-source.patch'))
            with self.assertRaisesRegex(ValueError, 'exact approved audit'):
                mesh.verify_observer_lineage(dict(observer_equivalence=lineage),{},receipt_path,'wrong')
            original_path.write_text(json.dumps({'inputs':{'emulator_source':'a','rv32':'b','helper':'c','geometry':'g'},
                                                   'fingerprint':'old'}))
            lineage['original_receipt_sha256'] = mesh.sha(original_path)
            lineage['original_fingerprint'] = 'old'
            with self.assertRaises(ValueError):
                mesh.verify_observer_lineage(dict(observer_equivalence=lineage),
                    {'emulator_source':'d','rv32':'e','helper':'f','geometry':'changed'},receipt_path,lineage['audit_sha256'])
