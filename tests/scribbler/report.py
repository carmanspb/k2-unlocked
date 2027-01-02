"""Require evidence from the selected engine and summarize every planned profile."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import box
from profiles import IMAGES, PANELS, scenario, unit_count
import topology
from guest_runtime import BUS, CLIENT

CFS_TRACE = [0, 1, 0, 2, 0, 1, 0, 2]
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


def topology_record(row, output):
    count = unit_count(row)
    if not count:
        return {}
    records = re.findall(r'^K2 TOPOLOGY (.+)$', output, re.M)
    if len(records) != 1:
        return {}
    try:
        record = json.loads(records[0])
        return record if record == topology.evidence(count, record['addresses']) else {}
    except (ValueError, KeyError, TypeError):
        return {}


def valid_trace(row, record, trace):
    if not unit_count(row):
        return True
    try:
        expected = topology.evidence(unit_count(row), record['addresses'])
        return record == expected and trace.get('slots') == expected['trace']
    except (ValueError, KeyError, TypeError):
        return False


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
        required.append('K2 STEP no CFS cold discovery')
    if row['case'] in ('solo', 'cfs'):
        checkpoints = ['production homed and meshed', 'production complete']
        selected = scenario(row)
        if selected == 'smoke':
            checkpoints.append('saved mesh reused')
        elif selected != 'standard':
            checkpoints += ['repeat production warmup cancel', 'preparing guards',
                            'same file restarted', 'active guards', 'paused guards',
                            'resumed motion']
        if selected == 'runout-active-cancel':
            checkpoints += ['external sensor runout paused', 'external sensor replenished',
                            'active cancel', 'restarted after active cancel']
        elif selected == 'paused-cancel':
            checkpoints += ['paused by webhooks', 'paused cancel', 'restarted after paused cancel']
        elif selected == 'cfs-lifecycle':
            checkpoints += ['tool-change guards', 'paused by webhooks']
        required.extend('K2 STEP ' + name for name in checkpoints)
    missing = [marker for marker in required if marker not in output]
    if unit_count(row) and not topology_record(row, output):
        missing.append('valid cold CFS topology evidence')
    if row['engine'] == 'guest' and 'Kernel panic' in output:
        missing.append('kernel panic')
    return missing


def hardware_bus_record(output, bus_log):
    if 'K2 STEP hardware bus ready' not in output:
        return {}
    match = re.search(r'^k2-bus event=transport_ready\b[^\n]*'
                      r'\bbuild=([0-9a-f]{40}) abi=([1-9][0-9]*)\b', bus_log, re.M)
    return dict(build=match[1], abi=int(match[2])) if match else {}


def record(row):
    output = read(Path('serial.log'))
    if row['engine'] == 'host':
        output += read(Path('klippy.log'))
    else:
        Path('klippy.log').write_text(output.partition('K2 LOG\n')[2])
    version = versions()
    missing = verify(row, output, version) if set(version) == VERSIONS else ['package metadata']
    hardware_bus = {}
    if row['engine'] == 'guest' and (Path('root') / CLIENT).is_file():
        bus_log = output.partition('K2 BUS LOG\n')[2].partition('K2 LOG\n')[0]
        Path('hardware-bus.log').write_text(bus_log)
        hardware_bus = hardware_bus_record(output, bus_log)
        if not hardware_bus:
            missing.append('packaged Hardware Bus readiness and persistent log')
        else:
            with (Path('root') / BUS).open('rb') as binary:
                hardware_bus['sha256'] = hashlib.file_digest(binary, 'sha256').hexdigest()
    steps = re.findall(r'^K2 STEP (.+)$', output, re.M)
    trace = box.evidence() if row['box'] else {}
    discovered = topology_record(row, output)
    if not valid_trace(row, discovered, trace):
        missing.append('expected physical toolhead transitions for discovered CFS mapping')
    passed = not missing and os.environ.get('OUTCOME') == 'success'
    images = [IMAGES[row[key]] for key in ('main', 'nozzle')]
    if row['box']:
        images.append(box.CFS[row['box']])
    result = dict(row, topology=discovered, trace=trace, versions=version, steps=steps, missing=missing, passed=passed,
                  hardware_bus=hardware_bus,
                  panel=PANELS[row['model']] if row['engine'] == 'guest' else None,
                  images=images)
    Path(row['id'] + '.json').write_text(json.dumps(result, indent=2))
    if not passed:
        raise SystemExit(f"Failed after {steps}, missing evidence {missing}")


def summarize(rows, directory):
    counts = {'Passed': 0, 'With warnings': 0, 'Failed': 0, 'Missing': 0}
    labels = {'solo': 'External spool', 'small': 'Small offset accepted',
              'zero': 'Zero offset rejected', 'cfs': 'Simulated CFS'}
    nightly = os.environ.get('NIGHTLY')
    lines = ['## Hardware combinations', '',
             f'Klipper source `{nightly}` with the candidate native helper and dependencies. Package versions below describe the baseline.' if nightly else
             'Each row uses the candidate’s Klipper and original main and nozzle applications.',
             'Guest CFS rows run the listed CFS application. Host CFS rows simulate the box.',
             'Motion and sensors are simulated. A tool change does not verify physical cutting.',
             '', '| Model | Engine | Main | Nozzle | Test | Result | Last checkpoint | Toolhead / feed timeouts / strokes |',
             '|---|---|---|---|---|---|---|---|']
    passed = True
    versions_seen = set()
    for row in rows:
        try:
            result = json.loads(read(directory / (row['id'] + '.json')) or '{}')
        except json.JSONDecodeError:
            result = {'missing': ['Invalid job report']}
        version = result.get('versions', {})
        if version:
            versions_seen.add(tuple(sorted(version.items())))
        trace = result.get('trace') or {}
        valid = (result.get('passed') is True and set(version) == VERSIONS
                 and all(result.get(k) == v for k, v in row.items())
                 and valid_trace(row, result.get('topology') or {}, trace))
        status = '🟢 Passed' if valid else ('🔴 Failed' if result else '⚪ Missing')
        passed &= valid
        last = (result.get('steps') or ['No checkpoint'])[-1]
        detail = '—'
        if trace:
            slots = ' → '.join('empty' if n == 0 else f'{(n-1)//4+1}{chr(65+(n-1)%4)}'
                               for n in trace['slots'])
            detail = f"{slots} / {trace['feed_timeouts']} / {trace['strokes']}"
            if valid and (trace['feed_timeouts'] != 0 or not trace['strokes']):
                status = '🟡 Passed with caveats'
        main, nozzle = (IMAGES[row[key]][0][:-4].split('_', 1)[1].replace('-mcu0_', '/').replace('-noz0_', '/')
                        for key in ('main', 'nozzle'))
        counts[{'🟢': 'Passed', '🟡': 'With warnings', '🔴': 'Failed', '⚪': 'Missing'}[status[0]]] += 1
        if not valid and result.get('missing'):
            last += ' · Missing ' + ', '.join(result['missing'][:3])
        model = row['model'].replace('K2', 'K2 ')
        test = f'CFS {row["box"]} ×{unit_count(row)}' if row['box'] else labels[row['case']]
        if row.get('smoke'):
            test += ' · short print with saved mesh'
        elif row.get('lifecycle'):
            test += ' · ' + scenario(row)
        lines.append(f"| {model} | {row['engine']} | `{main}` | `{nozzle}` | "
                     f"{test} | {status} | {last} | {detail} |")
    if len(versions_seen) > 1:
        lines += ['', '**Inconsistent versions across jobs. Check the per-job verdicts.**']
    for version in sorted(versions_seen):
        lines.append('')
        lines.extend(f'- {key} `{value}`' for key, value in version)
    success = passed and len(versions_seen) == 1
    verdict = 'Needs attention' if not success else (
        'Passed with warnings' if counts['With warnings'] else 'Passed')
    title = os.environ.get('REPORT_TITLE', 'Klipper validation')
    top = [f'# {title} — {verdict}', '',
           ' · '.join(f'**{label}** {count}' for label, count in counts.items()), '']
    if len(versions_seen) == 1:
        v = dict(next(iter(versions_seen)))
        if set(v) == VERSIONS:
            top.extend([f"Firmware `{v['firmware_version']}` · Kernel `{v['kernel_release']}` · "
                        f"{'Baseline Klipper' if nightly else 'Klipper'} `{v['klipper']}` · Configuration `{v['config']}`", ''])
    if counts['With warnings']:
        top.extend(['The print completed the requested checks. Review feed timeouts and '
                    'unconfirmed cutter movement in the affected rows.', ''])
    return '\n'.join(top + lines), success


if __name__ == '__main__':
    if sys.argv[1] == 'record':
        record(json.loads(os.environ['ROW']))
    else:
        summary, success = summarize(json.loads(os.environ['ROWS']), Path('reports'))
        Path('scribbler-summary.md').write_text(summary + '\n')
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as stream:
            print(summary, file=stream)
        sys.exit(0 if success else 1)
