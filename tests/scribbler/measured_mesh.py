"""Validate measured PRTouch profiles and adaptive-mesh footprints.

The profile is obtained from the actual guest bed_mesh status after a cold
print, not synthesized from the virtual bed's geometry. Only the profile
configuration may cross a clean-boot boundary; controller state must not.
"""
import hashlib
import json
import math
import re
from pathlib import Path


MARKER = 'K2 MEASURED MESH '
PARAMS = ('min_x', 'min_y', 'max_x', 'max_y', 'x_count', 'y_count',
          'mesh_x_pps', 'mesh_y_pps', 'algo', 'tension')


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def points_valid(points, nx, ny):
    return (isinstance(points, list) and len(points) == ny
            and all(isinstance(row, list) and len(row) == nx and all(map(finite, row))
                    for row in points))


def bounds_match(params, settings, counts):
    low, high = settings['mesh_min'], settings['mesh_max']
    return all(abs(params[f'min_{axis}'] - low[i]) < .001
               and abs(params[f'max_{axis}'] - high[i]) < .01 * counts[i]
               for i, axis in enumerate('xy'))


def capture(before, after, settings):
    """Accept only a new, matching full default profile from the cold guest."""
    if before.get('profiles') or before.get('profile_name') or before.get('probed_matrix') != [[]]:
        raise ValueError('Cold mesh already exists')
    profile = after.get('profiles', {}).get('default', {})
    params = profile.get('mesh_params', {})
    points = profile.get('points')
    nx, ny = settings['probe_count']
    if (nx, ny) != (11, 11) or set(params) != set(PARAMS):
        raise ValueError('Missing full mesh configuration')
    if (params['x_count'], params['y_count']) != (nx, ny) or not points_valid(points, nx, ny):
        raise ValueError('Invalid full mesh samples')
    if (not all(finite(params[k]) for k in PARAMS if k != 'algo')
            or params['algo'] not in ('bicubic', 'lagrange', 'direct')
            or not bounds_match(params, settings, (nx, ny))):
        raise ValueError('Invalid full mesh bounds/parameters')
    if (after.get('profile_name') != 'default' or after.get('probed_matrix') != points
            or after.get('mesh_min') != [params['min_x'], params['min_y']]
            or after.get('mesh_max') != [params['max_x'], params['max_y']]):
        raise ValueError('Saved profile does not match actual active mesh')
    return {'points': points, 'mesh_params': params}


def profile_text(profile):
    """Serialize exactly the validated guest profile (Klipper profile format)."""
    params, points = profile['mesh_params'], profile['points']
    if (set(params) != set(PARAMS) or not points_valid(points, 11, 11)
            or (params['x_count'], params['y_count']) != (11, 11)
            or params['algo'] not in ('bicubic', 'lagrange', 'direct')
            or not all(finite(params[k]) for k in PARAMS if k != 'algo')):
        raise ValueError('Invalid measured profile')
    lines = ['[bed_mesh default]', 'version: 1']
    lines.extend(f'{key}: {params[key]}' for key in PARAMS)
    lines.append('points:')
    lines.extend('  ' + ', '.join(f'{p:.6f}' for p in row) for row in points)
    return '\n'.join(lines) + '\n'


def fingerprint(inputs):
    """Bind reusable calibration to exact selected hardware/software inputs."""
    if not inputs or any(not isinstance(v, str) or not v for v in inputs.values()):
        raise ValueError('Missing calibration provenance')
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def verify_adaptive(status, settings, lower, upper, saved):
    """Check actual probe dimensions/bounds and that default profile stayed intact."""
    if status.get('profiles', {}).get('default') != saved:
        raise ValueError('Adaptive print replaced its measured full profile')
    low, high = settings['mesh_min'], settings['mesh_max']
    nx, ny = settings['probe_count']
    margin = settings.get('adaptive_margin', 5.)
    expected_low = [max(low[i], lower[i] - margin) for i in range(2)]
    expected_high = [min(high[i], upper[i] + margin) for i in range(2)]
    min_points = 4 if settings.get('algorithm', 'bicubic') == 'bicubic' else 3
    counts = [max(min_points, math.ceil((expected_high[i]-expected_low[i]) /
              ((high[i]-low[i]) / (count-1))) + 1)
              for i, count in enumerate((nx, ny))]
    actual_low, actual_high = status.get('mesh_min'), status.get('mesh_max')
    if (not actual_low or not actual_high or counts[0] * counts[1] >= nx * ny
            or not points_valid(status.get('probed_matrix'), *counts)
            or any(abs(actual_low[i] - expected_low[i]) >= .001
                   or abs(actual_high[i] - expected_high[i]) >= .01 * counts[i]
                   or actual_low[i] > lower[i] or actual_high[i] < upper[i]
                   for i in range(2))):
        raise ValueError('Adaptive mesh does not cover the actual footprint at the expected resolution')
    return {'bounds': [actual_low, actual_high], 'counts': counts}


def parse_logged_profile(output):
    """Recover only a complete production save block corroborated by every probe.

    This accepts a scoped calibration even when a later print phase fails.
    It cannot reconstruct a missing sample or infer a profile from nominal
    geometry. The exact captured matrix must agree with the actual probes.
    """
    output = output.replace('\r\n', '\n')
    if output.count('Mesh Bed Leveling Complete') != 1:
        raise ValueError('Missing or ambiguous completed contact mesh')
    before, after = output.split('Mesh Bed Leveling Complete', 1)
    if before.count('bed_mesh: generated points') != 1 or 'save_config: set [bed_mesh default]' in before:
        raise ValueError('Missing fresh full-grid measurement boundary')
    reference = re.findall(r'bed_mesh: setting zero reference at \(([-.\d]+), ([-.\d]+), ([-.\d]+)\)', before)
    if len(reference) != 1:
        raise ValueError('Missing unique zero reference')
    reference = tuple(map(float, reference[0]))
    profile = parse_saved_profile(after)
    return verify_logged_grid(before, profile, reference)


def parse_saved_profile(after):
    if 'save_config: set [bed_mesh default] version = 1' not in after:
        raise ValueError('Missing profile version')
    section = after.split('Bed Mesh state has been saved to profile [default]', 1)
    if len(section) != 2 or section[0].count('save_config: set [bed_mesh default] points =') != 1:
        raise ValueError('Missing confirmed default profile save')
    block = section[0]
    points_text = block.split('save_config: set [bed_mesh default] points =', 1)[1].split('save_config:', 1)[0]
    points = [[float(value) for value in line.split(',')] for line in points_text.strip().splitlines()]
    logged = dict(re.findall(r'^save_config: set \[bed_mesh default\] (\w+) = (.+)$', block, re.M))
    if not all(key in logged for key in PARAMS):
        raise ValueError('Missing exact profile parameters')
    params = {key: (logged[key] if key == 'algo' else float(logged[key])) for key in PARAMS}
    for key in ('x_count', 'y_count', 'mesh_x_pps', 'mesh_y_pps'):
        if not params[key].is_integer():
            raise ValueError('Invalid integral profile parameters')
        params[key] = int(params[key])
    profile = {'points': points, 'mesh_params': params}
    profile_text(profile)  # strict profile shape and finite numbers
    return profile


def verify_logged_grid(before, profile, reference):
    params, points = profile['mesh_params'], profile['points']
    nx, ny = params['x_count'], params['y_count']
    probes = re.findall(r'probe: at ([-.\d]+),([-.\d]+) bed will contact at z=([-.\d]+)', before)[-nx*ny:]
    generated = re.findall(r'^\s*\d+\s*\|\s*\([-.\d]+, [-.\d]+\)\s*\|\s*\(([-.\d]+), ([-.\d]+)\)', before, re.M)
    coords = [(float(x), float(y)) for x,y,_ in probes]
    if (len(coords) != nx * ny or len(set(coords)) != nx * ny
            or len(generated) not in (50, nx * ny)
            or coords[:len(generated)] != [tuple(map(float, pair)) for pair in generated]):
        raise ValueError('Actual probe coordinates do not match the generated full grid')
    actual = {coordinate: float(probe[2]) for coordinate,probe in zip(coords,probes)}
    xs, ys = sorted({x for x,y in coords}), sorted({y for x,y in coords})
    if (len(xs), len(ys)) != (nx,ny) or any(not finite(v) for v in actual.values()):
        raise ValueError('Incomplete actual grid')
    for axis, values in zip('xy', (xs,ys)):
        spacing = (params['max_'+axis] - params['min_'+axis]) / (len(values)-1)
        if spacing <= 0 or any(abs(v-(params['min_'+axis]+i*spacing)) > .001 for i,v in enumerate(values)):
            raise ValueError('Actual probe grid does not span the saved profile')
    if reference[:2] not in actual or abs(actual[reference[:2]]-reference[2]) > .000001:
        raise ValueError('Zero reference not corroborated by actual contact sample')
    maximum_error = max(abs(value - (actual[(x,y)] - reference[2]))
                        for y,line in zip(ys,points) for x,value in zip(xs,line))
    if maximum_error > .000001:
        raise ValueError('Saved profile does not match measured probe heights')
    return {'profile': profile, 'probe_count': len(actual), 'reference': list(reference),
            'spacing': [xs[1]-xs[0], ys[1]-ys[0]], 'generated_prefix': len(generated),
            'max_abs_error': maximum_error}


ADAPTIVE_MARKER = 'K2 STEP measured adaptive mesh '


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def tree_sha(path):
    path = Path(path)
    files = {str(file.relative_to(path)): sha(file) for file in sorted(path.rglob('*')) if file.is_file()}
    if not files:
        raise ValueError('Missing calibration input tree')
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def workspace_inputs(row, units, work=Path('.')):
    """Exact local/equivalent immutable fixture binding for calibration reuse."""
    model = row['model']
    return {'model': model, 'main': row['main'], 'nozzle': row['nozzle'], 'cfs': row['box'],
            'units': str(units), 'motor': row.get('extruder_variant', '023'),
            'emulator_source': (work/'scribbler-revision.txt').read_text().strip(),
            'candidate_manifest': sha(work/'manifest.json'), 'kernel': sha(work/'boot.img'),
            'arm': sha(work/'qemu'), 'rv32': sha(work/'qemu-rv32'),
            'helper': sha(work/'fork/tools/k2-wch/stock_controllers.py'),
            'printer_geometry': sha(work/'printer.json'), 'boards': sha(work/'boards'),
            'firmware_tree': tree_sha(work/'firmware'),
            'config_tree': tree_sha(work/'root/etc/k2-unlocked/defaults/klipper'),
            'klipper_tree': tree_sha(work/'root/usr/lib/k2-unlocked/klipper/klippy'),
            'print_fixture': sha(work/f'root/tools/probe/fixtures/{model}-{row["case"]}.gcode')}


def verified_profile(receipt, expected, raw_serial):
    """Reject a calibration from any other exact source, fixture, or profile."""
    if (receipt.get('schema') != 1 or receipt.get('scope') != 'measured-contact-mesh-only'
            or receipt.get('inputs') != expected or receipt.get('fingerprint') != fingerprint(expected)
            or not re.fullmatch(r'[0-9a-f]{64}', receipt.get('serial_sha256', ''))
            or receipt.get('probe_count') != 121 or not finite(receipt.get('max_abs_error'))
            or not 0 <= receipt['max_abs_error'] <= .000001):
        raise ValueError('Measured calibration evidence does not match exact selected inputs')
    if hashlib.sha256(raw_serial).hexdigest() != receipt['serial_sha256']:
        raise ValueError('Calibration serial evidence hash mismatch')
    observed = parse_logged_profile(raw_serial.decode(errors='replace'))
    if any(receipt.get(key) != value for key,value in observed.items()):
        raise ValueError('Calibration receipt does not match actual logged contact measurements')
    return profile_text(receipt['profile'])


def valid_adaptive_proof(proof, lower=(140, 140), upper=(172, 152)):
    """Validate the independent host receipt from the verified guest marker."""
    if not isinstance(proof, dict):
        return False
    counts = proof.get('counts')
    bounds = proof.get('bounds')
    return (isinstance(counts, list) and len(counts) == 2
            and all(type(n) is int and 3 <= n <= 11 for n in counts)
            and counts[0] * counts[1] < 121
            and isinstance(bounds, list) and len(bounds) == 2
            and all(isinstance(pair, list) and len(pair) == 2 and all(map(finite, pair)) for pair in bounds)
            and all(lo <= target_lo < target_hi <= hi for lo, target_lo, target_hi, hi in
                    zip(bounds[0], lower, upper, bounds[1])))


def verify_observer_lineage(receipt, expected, receipt_path, approved_audit_sha):
    """Authorize only a locally reviewed exact observer-derived calibration.

    The caller provides the already approved audit digest, not a generic
    bypass. No hosted producer generates or consumes this kind of receipt.
    """
    path = Path(receipt_path).parent
    lineage = receipt.get('observer_equivalence', {})
    audit_path = path/'audit.json'
    original_path = path/'original-measured-mesh-receipt.json'
    if (not approved_audit_sha or approved_audit_sha != lineage.get('audit_sha256')
            or sha(audit_path) != approved_audit_sha
            or sha(original_path) != lineage.get('original_receipt_sha256')
            or sha(path/'audited-source.patch') != lineage.get('source_patch_sha256')):
        raise ValueError('Observer calibration requires its exact approved audit and original evidence')
    original = json.loads(original_path.read_text())
    audit = json.loads(audit_path.read_text())
    prior = original['inputs']
    if (original.get('fingerprint') != lineage.get('original_fingerprint')
            or set(prior) != set(expected)
            or audit.get('changed_paths') != ['qemu/hw/riscv/wch_qingke_app.c', 'tools/k2-wch/stock_controllers.py']
            or audit.get('from_source') != prior['emulator_source']
            or audit.get('to_source') != expected['emulator_source']
            or audit.get('source_patch_sha256') != lineage['source_patch_sha256']
            or audit.get('original_receipt_sha256') != lineage['original_receipt_sha256']
            or audit.get('original_serial_sha256') != original['serial_sha256']
            or receipt.get('calibration_origin') != prior['emulator_source']
            or receipt.get('serial_sha256') != original['serial_sha256']
            or receipt.get('profile') != original['profile']):
        raise ValueError('Observer calibration lineage does not match its source')
    changed = {key: {'old': prior[key], 'new': expected[key]} for key in prior if prior[key] != expected[key]}
    unchanged = {key: prior[key] for key in prior if prior[key] == expected[key]}
    if (set(changed) != {'emulator_source', 'rv32', 'helper'}
            or changed != audit.get('changed_inputs') or unchanged != audit.get('unchanged_inputs')):
        raise ValueError('Observer audit cannot change any calibration or plant input')
    verified_profile(original, prior, (path/'serial.log').read_bytes())


def record_calibration(row, work=Path('.')):
    """Export only completed contact measurement, independent of print result."""
    import controller_evidence as ce
    import profiles
    serial = (work/'serial.log').read_bytes()
    output = serial.decode(errors='replace')
    if 'K2 STEP hardware bus ready' not in output or 'K2 STEP motors ready' not in output:
        raise ValueError('Missing real packaged bus and motor readiness')
    receipt = json.loads((work/ce.RECEIPT).read_text())
    endpoints = receipt['endpoints']
    expected = ce.expected_endpoints(row)
    actual = {(entry['bus'], entry['role'], entry['address']): entry['sha256'] for entry in endpoints}
    if (len(endpoints) != len(expected) or actual != expected or receipt.get('modeled_responders') != []
            or receipt.get('nozzle_external') is not True or not ce.wire_timing_verified(receipt,endpoints)
            or not ce.offsets_verified(row,endpoints) or any(entry.get('errors') for entry in endpoints)):
        raise ValueError('Calibration requires actual selected controller topology and clean wire evidence')
    inputs = workspace_inputs(row, profiles.unit_count(row), work)
    record = {'schema': 1, 'scope': 'measured-contact-mesh-only', 'print_qualification': 'separate-verdict', 'inputs': inputs,
              'fingerprint': fingerprint(inputs), 'serial_sha256': hashlib.sha256(serial).hexdigest(),
              **parse_logged_profile(output)}
    # No print result is inferred from the calibration artifact.
    (work/'measured-mesh-receipt.json').write_text(json.dumps(record, sort_keys=True, indent=2)+'\n')
    return record


if __name__ == '__main__':
    import os
    import sys
    if sys.argv[1:] != ['record']:
        raise SystemExit('Expected measured_mesh.py record')
    record_calibration(json.loads(os.environ['ROW']))
