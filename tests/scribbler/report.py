"""Require evidence from the selected engine and summarize every planned profile."""
import json
import os
import re
import sys
from pathlib import Path

from profiles import IMAGES, PANELS, supported

VERSIONS = {'config', 'klipper', 'kernel_release', 'firmware_version', 'zip_sha256'}


def read(path):
    return path.read_text(errors='replace') if path.is_file() else ''


def versions():
    package_db = read(Path('upper/lib/apk/db/installed'))
    versions = dict(re.findall(r'^P:k2-unlocked-(klipper|config)\nV:(\S+)', package_db, re.M))
    manifest = json.loads(read(Path('manifest.json')) or '{}')
    for name in ('kernel_release', 'firmware_version', 'zip_sha256'):
        if name in manifest:
            versions[name] = manifest[name]
    return versions


def verify(row, output, version):
    required = ["Loaded MCU 'mcu'", "Loaded MCU 'nozzle_mcu'"]
    if row['engine'] == 'guest':
        model = row['model'].replace('K2', 'K2 ')
        required += [f'Machine model: Creality {model}', 'K2 GUEST ' + version['kernel_release'],
                     'K2 EXIT 0', 'k2-panel-enabled=' + PANELS[row['model']]]
    if row['case'] == 'zero':
        required.append('K2 STEP rejected zero')
    else:
        required.append('K2 STEP motors ready')
    if row['case'] == 'solo':
        required.append('K2 STEP homed')
    if row['case'] in ('solo', 'cfs'):
        required.extend(['K2 STEP repeat warmup cancel', 'K2 STEP paused',
                         'K2 STEP resumed motion', 'K2 STEP cancelled'])
    if row['case'] == 'cfs':
        required.extend(['K2 STEP loaded 0', 'K2 STEP loaded 1'])
    missing = [marker for marker in required if marker not in output]
    if row['engine'] == 'guest' and 'Kernel panic' in output:
        missing.append('kernel panic')
    return missing


def record(row):
    output = read(Path('serial.log'))
    if row['engine'] == 'host':
        output += read(Path('klippy.log'))
    else:
        Path('klippy.log').write_text(output.partition('K2 LOG\n')[2])
    version = versions()
    missing = verify(row, output, version) if set(version) == VERSIONS else ['package metadata']
    steps = re.findall(r'^K2 STEP (.+)$', output, re.M)
    passed = not missing and os.environ.get('OUTCOME') == 'success'
    result = dict(row, versions=version, steps=steps, missing=missing, passed=passed,
                  panel=PANELS[row['model']] if row['engine'] == 'guest' else None,
                  images=[IMAGES[row[key]] for key in ('main', 'nozzle')])
    Path(row['id'] + '.json').write_text(json.dumps(result, indent=2))
    if not passed:
        raise SystemExit(f"Failed after {steps}, missing evidence {missing}")


def summarize(rows, directory):
    lines = ['## Direct MCU execution', '',
             'The main and nozzle MCUs run Creality applications. Motors, sensors and CFS are simulated.',
             'Solo uses the external spool. CFS uses G32 153. Small and zero check motor startup only.',
             'Orange rows have no MCU model and are excluded from the runner verdict.',
             '', '| Model | Engine | Main | Nozzle | Test | Result | Last checkpoint |',
             '|---|---|---|---|---|---|---|']
    passed = True
    versions_seen = set()
    for row in rows:
        result = json.loads(read(directory / (row['id'] + '.json')) or '{}')
        version = result.get('versions', {})
        if version:
            versions_seen.add(tuple(sorted(version.items())))
        if not supported(row):
            status, last = '🟠 Unsupported', 'GD32F502 unavailable'
        else:
            valid = (result.get('passed') is True and set(version) == VERSIONS
                     and all(result.get(k) == v for k, v in row.items()))
            status = '🟢 Passed' if valid else ('🔴 Failed' if result else '⚪ Missing')
            passed &= valid
            last = (result.get('steps') or ['No checkpoint'])[-1]
        main, nozzle = (IMAGES[row[key]][0][:-4] for key in ('main', 'nozzle'))
        lines.append(f"| {row['model']} | {row['engine']} | `{main}` | `{nozzle}` | "
                     f"{row['case']} | {status} | {last} |")
    if len(versions_seen) > 1:
        lines += ['', '**Inconsistent versions across jobs. Check the per-job verdicts.**']
    for version in sorted(versions_seen):
        lines.append('')
        lines.extend(f'- {key} `{value}`' for key, value in version)
    return '\n'.join(lines), passed and len(versions_seen) == 1


if __name__ == '__main__':
    if sys.argv[1] == 'record':
        record(json.loads(os.environ['ROW']))
    else:
        summary, success = summarize(json.loads(os.environ['ROWS']), Path('reports'))
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as stream:
            print(summary, file=stream)
        sys.exit(0 if success else 1)
