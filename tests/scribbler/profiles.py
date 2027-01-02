"""Pinned direct-MCU inputs and the release integration matrix."""
import base64
import hashlib
import json
import os
import sys
import shutil
import zipfile
from pathlib import Path

from bus_faults import CASES, MOTOR_FAULTS

# The first part of a filename identifies the board. The second is its firmware.
IMAGES = {
    'PLUS': ('mcu0_140_G32-mcu0_022_000.bin', '846867c1007a8534865c5fd69f5447cdc56c7df50dc3d93b067ff5d22af6b181'),
    'PRO32': ('mcu0_120_G32-mcu0_003_000.bin', '55551d6b5fcaeeceaa8c2fbc28132a53b28afc01cb8b9412eceed598e5c9b0bc'),
    'PRO50': ('mcu0_120_G50-mcu0_005_000.bin', '88af7ae8fffdd686f85e3b7a5fb469f07f30293bdb03be5f0ec4f04fa27beb4e'),
    'HEAD30': ('noz0_130_G30-noz0_021_000.bin', '6915e65bcbc543857a915ea93e4f0000879c851865efe776d83a8c9354be3208'),
    'HEAD50': ('noz0_130_G50-noz0_025_000.bin', 'c28dc047d80d8f5b1d343cd04581add823e98c09fbb622eed94e1e9bc4dd20ee'),
}

CFS = {
    'G30-150': ('cfs0_050_G30-cfs0_000_150.bin', 'bde552ef5056037989457e294f88cfa7590b4c9251cda5e40adf0a4fae46c5a3'),
    'G32-153': ('cfs0_050_G32-cfs0_000_153.bin', '5b076563f474da1e8741ee88a9b019c2dcb1b7de6c1c651f201f1be61c345dea'),
}

# F008 (Plus) and F012 (Pro) stock 1.1.8.9 applications are byte-identical.
# Never store these proprietary firmware images in the source or build archive.
CONTROLLERS = {
    'MOTOR': ('mot0_023_C30-mot2_002_081.bin', '92ff31301827406519ccad899125aa7895eeaefef240713b5543011bb7675826'),
    'MOTOR_022': ('mot0_022_C30-mot2_002_081.bin', '67b364a627c1609727a8add8237ed8e602326997af1866b34f88c7412198b3f7'),
    'RFID': ('rfd0_010_G21-rfd0_000_010.bin', '23eeaa282f70afebfe1a1f88d990276e324fad0c4fdc29fe082c6a6809dd43ca'),
    'BELT': ('bet0_023_C03-bet0_000_001.bin', 'a4c03fe286f4da04e8fd31bf50c33717d7bcec6487bc17b050ee17e556075d40'),
}

# The Pro pairings are test candidates. They do not establish shipped combinations.
MODELS = {
    'K2Plus': [('PLUS', 'HEAD30')],
    'K2Pro': [('PRO32', 'HEAD30'), ('PRO32', 'HEAD50'), ('PRO50', 'HEAD30'), ('PRO50', 'HEAD50')],
}
PANELS = {'K2Plus': 'gc9503cv_ue_480_800', 'K2Pro': 'st7701_9bit_mipi_tjc_480_800'}


def fault_matrix(model, engine, genuine=False):
    if engine != 'guest':
        raise ValueError('Hardware Bus fault tests require an ARM guest')
    rows = []
    for row in matrix(model, engine, 'smoke'):
        if row['case'] != 'cfs' or unit_count(row) != 1:
            continue
        if row['main'] == 'PLUS' and row['box'] == 'G32-153':
            names = CASES
        elif (row['main'], row['nozzle'], row['box']) == ('PRO32', 'HEAD50', 'G32-153'):
            names = ('active-crc', 'active-storm', 'active-daemon-crash')
        else:
            continue
        for name in names:
            if not genuine and CASES[name][0] in (*MOTOR_FAULTS, 'owner-loss'):
                continue  # These scenarios require an actual emitted stock response.
            selected = dict(row, fault=name, id=row['id'] + '-' + name)
            rows.append(dict(selected, genuine=True) if genuine else selected)
    if not rows:
        raise ValueError('No matching fault profiles')
    return rows


def alternate_motor_controls(rows):
    # Retain the verified 023 main axes. The older 022 application has
    # separate genuine nozzle/extruder evidence, not an all-022 topology.
    # Exercise one representative mixed full CFS print per printer model.
    return [dict(row, genuine=True, extruder_variant='022', id=row['id'] + '-extruder-022')
            for row in rows if row['case'] == 'cfs' and row['box'] == 'G32-153'
            and (row['main'] == 'PLUS' or (row['main'], row['nozzle']) == ('PRO32', 'HEAD50'))]


PROTOCOL_MODEL = 'protocol-model'
GENUINE_STOCK = 'genuine-stock'


def emulation_mode(row):
    return GENUINE_STOCK if row.get('genuine') is True else PROTOCOL_MODEL


def planned_matrix(model, engine, suite, nightly_revision, mode):
    # Genuine controller execution is a deliberate nightly configuration,
    # not an implicit consequence of selecting a regular fault suite.
    if mode not in (PROTOCOL_MODEL, GENUINE_STOCK):
        raise ValueError('Unsupported emulation mode')
    genuine = mode == GENUINE_STOCK
    if genuine != (suite == 'nightly') or genuine != bool(nightly_revision):
        raise ValueError('Genuine stock mode requires the explicit nightly suite and source revision')
    if genuine and (engine != 'guest' or len(nightly_revision) != 40
                    or any(c not in '0123456789abcdef' for c in nightly_revision)):
        raise ValueError('Genuine stock mode requires an ARM guest and exact nightly revision')
    rows = matrix(model, engine, suite)
    if not rows or any(emulation_mode(row) != mode for row in rows):
        raise ValueError('Mixed or unexpected emulation mode in matrix')
    return rows


def verify_row_mode(row):
    mode = os.environ.get('SCRIBBLER_EMULATION_MODE')
    if mode is not None and mode != emulation_mode(row):
        raise ValueError('Selected row does not match required emulation mode')


def multicfs_rows(rows):
    """New genuine-only scenarios; frozen regular/release profiles are unchanged."""
    additions = []
    for row in rows:
        if row['case'] != 'cfs' or row['box'] != 'G32-153':
            continue
        if row['main'] == 'PLUS':
            additions.append(dict(row, genuine=True, cfs_units=3,
                                  multicfs='second-print', id=row['id'] + '-three-unit-second-print'))
        elif (row['main'], row['nozzle']) == ('PRO32', 'HEAD30'):
            additions.append(dict(row, genuine=True, cfs_units=4,
                                  multicfs='startup-link-reclaim', id=row['id'] + '-fourth-link-reclaim'))
    return additions


def refill_rows(rows):
    return [dict(row, genuine=True, refill=True, id=row['id'] + '-source-refill')
            for row in rows if row['main'] == 'PLUS' and row['nozzle'] == 'HEAD30'
            and row['case'] == 'cfs' and row['box'] == 'G32-153']


def matrix(model, engine, suite):
    if suite == 'bus-faults':
        return fault_matrix(model, engine)
    if suite in ('smoke', 'smoke-solo', 'nightly'):
        if engine != 'guest':
            raise ValueError('Release and nightly tests require an ARM guest')
        rows = matrix(model, engine, 'solo' if suite == 'smoke-solo' else 'all')
        if suite == 'nightly':
            ordinary = matrix(model, engine, 'lifecycle') + rows
            return ([dict(row, genuine=True) for row in ordinary] + alternate_motor_controls(rows)
                    + fault_matrix(model, engine, genuine=True) + multicfs_rows(rows) + refill_rows(rows))
        return [dict(row, smoke=True) if row['case'] in ('solo', 'cfs') else row
                for row in rows]
    if suite == 'lifecycle':
        if engine != 'guest':
            raise ValueError('Lifecycle tests require an ARM guest')
        return [dict(row, lifecycle=True, id=row['id'] + '-lifecycle')
                for row in matrix(model, engine, 'all')
                if lifecycle_scenario(row) != 'standard']
    if engine not in ('host', 'guest') or suite not in ('solo', 'cfs', 'all'):
        raise ValueError('Unsupported engine or suite')
    rows = []
    for printer, pairs in MODELS.items():
        if model not in ('all', printer):
            continue
        for main, nozzle in pairs:
            cases = ['solo', 'cfs'] if suite == 'all' else [suite]
            if suite == 'all' and printer == 'K2Plus':
                cases.extend(['small', 'zero'])
            for case in cases:
                boxes = CFS if case == 'cfs' and engine == 'guest' else ['']
                for box in boxes:
                    suffix = f'-{box}' if box else ''
                    rows.append(dict(id=f'{engine}-{main}-{nozzle}-{case}{suffix}', model=printer,
                                     main=main, nozzle=nozzle, case=case, engine=engine, box=box))
    if not rows:
        raise ValueError('No matching hardware')
    if engine == 'guest' and suite == 'all':
        # Prioritize the multi-unit jobs when runners are scarce.
        return sorted(rows, key=lambda row: (
            -unit_count(row), row['case'] != 'solo'))
    return sorted(rows, key=lambda row: row["case"] != "cfs")



def unit_count(row):
    if 'multicfs' in row:
        expected = {'second-print': ('PLUS', 'HEAD30', 3),
                    'startup-link-reclaim': ('PRO32', 'HEAD30', 4)}.get(row['multicfs'])
        if (row.get('genuine') is not True or row['engine'] != 'guest'
                or row['case'] != 'cfs' or row['box'] != 'G32-153'
                or expected != (row['main'], row['nozzle'], row.get('cfs_units'))):
            raise ValueError('Unsupported explicit multi-CFS profile')
        return row['cfs_units']
    if 'cfs_units' in row:
        raise ValueError('Explicit unit count requires a reviewed multi-CFS case')
    if row['engine'] != 'guest' or not row['box']:
        return 0
    if row['main'] == 'PRO32' and row['nozzle'] == 'HEAD30':
        return {'G30-150': 2, 'G32-153': 4}[row['box']]
    return 1


def scenario(row):
    if row.get('multicfs'):
        unit_count(row)
        return 'multicfs-' + row['multicfs']
    if row.get('refill'):
        if (row.get('genuine') is not True or row.get('fault') or row['engine'] != 'guest'
                or (row['main'], row['nozzle'], row['case'], row['box']) !=
                    ('PLUS', 'HEAD30', 'cfs', 'G32-153') or unit_count(row) != 1):
            raise ValueError('Unsupported genuine source-refill profile')
        return 'refill-source'
    if row.get('adaptive_diagnostic'):
        return 'adaptive-diagnostic'
    if row.get('smoke'):
        return 'smoke'
    return lifecycle_scenario(row) if row.get('lifecycle') else 'standard'


def lifecycle_scenario(row):
    if row['case'] == 'solo' and row['nozzle'] == 'HEAD30':
        if row['main'] == 'PLUS':
            return 'runout-active-cancel'
        if row['main'] == 'PRO32':
            return 'paused-cancel'
    if (row['case'] == 'cfs' and row['main'] == 'PLUS'
            and row['box'] == 'G32-153'):
        return 'cfs-lifecycle'
    return 'standard'


def controller_inputs(row):
    if not row.get('genuine'):
        return {}
    variant = row.get('extruder_variant', '023')
    if 'motor_variant' in row or variant not in ('022', '023'):
        raise ValueError('Unsupported stock motor topology')
    inputs = {'MOTOR': 'MOTOR', 'RFID': 'RFID'}
    if variant == '022':
        inputs['EXTRUDER'] = 'MOTOR_022'
    if row['model'] == 'K2Plus':
        inputs['BELT'] = 'BELT'
    return inputs


def controller_images(row):
    images = {}
    for role, key in controller_inputs(row).items():
        name, digest = CONTROLLERS[key]
        encoded = (''.join(os.environ.get(f'{key}_{i}', '') for i in range(1, 5))
                   if key.startswith('MOTOR') else os.environ.get(key, ''))
        path = Path('firmware') / name
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            try:
                data = base64.b64decode(encoded, validate=True)
            except ValueError as exc:
                raise ValueError(f'Invalid stock {key} firmware encoding') from exc
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f'Missing or mismatched stock {key} firmware')
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Mismatched stock {key} firmware')
        images[role] = path
    return images


def images(row):
    verify_row_mode(row)
    suite = ('nightly' if row.get('genuine') else 'bus-faults' if row.get('fault') else
             'smoke' if row.get('smoke') else 'lifecycle' if row.get('lifecycle') else 'all')
    selected = row
    if row.get('adaptive_diagnostic'):
        if (os.environ.get('SCRIBBLER_LOCAL_ADAPTIVE_DIAGNOSTIC') != '1'
                or row['id'] != 'guest-PLUS-HEAD30-cfs-G32-153-adaptive-diagnostic'
                or row.get('genuine') is not True or row.get('fault')):
            raise ValueError('Adaptive diagnostic is a local genuine Plus control only')
        selected = dict(row, id=row['id'].removesuffix('-adaptive-diagnostic'))
        del selected['adaptive_diagnostic']
    if selected not in matrix(row['model'], row['engine'], suite):
        raise ValueError('Unsupported profile or MCU family')
    files = []
    for key in (row['main'], row['nozzle']):
        name, digest = IMAGES[key]
        path = Path('firmware') / name
        if not path.exists() and os.environ.get(key):
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(base64.b64decode(os.environ[key], validate=True))
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Missing or mismatched {name}, check K2_MCU_{key}')
        files.append(name)
    if row['box']:
        name, digest = CFS[row['box']]
        path = Path('firmware') / name
        if not path.exists():
            encoded = ''.join(os.environ.get(f'CFS_{i}', '') for i in range(1, 9))
            data = base64.b64decode(encoded, validate=True)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f'Missing or mismatched {name}')
            path.write_bytes(data)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Mismatched {name}')
    controller_images(row)
    return files


def unpack(folder, package_only=False):
    pattern = 'klipper-guest.zip' if package_only else 'k2-unlocked-v*.zip'
    archive, = Path(folder).glob(pattern)
    with archive.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if archive.with_suffix('.zip.sha256').read_text().split()[0] != digest:
        raise ValueError('Candidate ZIP checksum mismatch')
    with zipfile.ZipFile(archive) as package:
        manifest = json.loads(package.read('manifest.json'))
        if package_only:
            for name in ('boot.img', 'installed.tar'):
                with package.open(name) as source, Path(name).open('xb') as dest:
                    shutil.copyfileobj(source, dest)
        else:
            for name in ('boot.img', 'rootfs.ext4'):
                with package.open(name) as source, Path(name).open('xb') as dest:
                    shutil.copyfileobj(source, dest)
                with Path(name).open('rb') as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != manifest['files'][name]:
                        raise ValueError('Checksum mismatch for ' + name)
    Path('manifest.json').write_text(json.dumps(dict(manifest, zip_sha256=digest)))


if __name__ == '__main__':
    if sys.argv[1] == 'matrix':
        rows = matrix(*sys.argv[2:])
        print(json.dumps(rows))
    elif sys.argv[1] == 'plan':
        print(json.dumps(planned_matrix(*sys.argv[2:])))
    elif sys.argv[1] in ('unpack', 'package'):
        unpack(sys.argv[2], sys.argv[1] == 'package')
    elif sys.argv[1] == 'images':
        images(json.loads(os.environ['ROW']))
