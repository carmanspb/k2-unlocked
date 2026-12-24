"""Render the integrated selection without modifying any build or release."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tomllib


def jobs(source):
    repo = source['repository']
    if not re.fullmatch(r'carmanspb/k2-unlocked[-a-z0-9]*', repo):
        raise ValueError('Unexpected source repository')
    run, attempt = int(source['run_id']), int(source['run_attempt'])
    endpoint = f'repos/{repo}/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100'
    try:
        response = subprocess.check_output(['gh', 'api', endpoint], text=True, timeout=30)
        return json.loads(response)['jobs']
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return []


def evidence(rows):
    steps = {}
    for job in rows:
        if job['conclusion'] != 'success':
            continue
        for step in job.get('steps') or []:
            if steps.get(step['name']) != 'success':
                steps[step['name']] = step['conclusion']
    payload = steps.get('Build component payload on a verified reuse miss')
    if payload == 'success':
        return 'Built'
    if payload == 'skipped' and steps.get('Restore verified bytes and checksum expectations') == 'success':
        return 'Verified reuse'
    if steps.get('Build or reuse individual service payloads') == 'success':
        return ('Services built' if steps.get('Restore verified service payloads') == 'skipped'
                else 'Services prepared (individual reuse possible)')
    if steps.get('Upload unchanged Platform candidate') == 'success':
        return 'Platform release reused'
    if steps.get('Alpine') == 'success':
        if steps.get('Cache pinned downloads') == steps.get('Alpine wheelhouse') == 'skipped':
            return 'Platform built without layer cache'
        return 'Platform prepared (layer reuse possible)'
    return 'Unknown'


def render(candidate, projects, lookup=jobs):
    request = candidate['orchestration']['request_id']
    versions = candidate['version_inputs']['packages']
    feed = candidate['feed']
    lines = [f"## {candidate['channel'].title()} release inputs · request {request}", '',
             f"Feed `{feed['release_tag']}` · bundle SHA-256 `{feed['bundle_sha256']}`", '',
             '| Package | Version | Source commit | Workflow commit | Run / attempt | Artifact / SHA-256 | Preparation |',
             '|---|---|---|---|---|---|---|']
    platform = candidate['platform']
    entries = [('Platform', platform.get('source', {}), {'Platform': platform['version']})]
    for key, source in sorted(candidate['components'].items()):
        project = projects[key]
        names = project.get('services') or [project['package']]
        entries.append((key, source, {name: versions.get(name, 'unknown') for name in names}))
    for key, source, packages in entries:
        run = source.get('run_id')
        attempt = source.get('run_attempt')
        status = evidence(lookup(source)) if run and attempt else 'Unknown'
        if not run and source.get('release_tag'):
            status = 'Retained release ' + source['release_tag']
        url = f"https://github.com/{source.get('repository')}/actions/runs/{run}"
        link = f'[{run} / {attempt}]({url}/attempts/{attempt})' if run and attempt else '—'
        for name, version in packages.items():
            lines.append(f"| {name} | {version} | `{source.get('source_commit', '—')}` | "
                         f"`{source.get('workflow_commit', '—')}` | {link} | "
                         f"{source.get('artifact_id', '—')} / `{source.get('sha256', '—')}` | {status} |")
    lines.extend(['', 'Preparation describes the referenced run. A later release can retain these same bytes.',
                  'Checksums identify preparation archives. Services share one archive. Unknown means no conclusive job evidence.'])
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, default=Path('config/release-candidate.json'))
    parser.add_argument('--projects', type=Path, required=True)
    args = parser.parse_args()
    print(render(json.loads(args.candidate.read_text()), tomllib.loads(args.projects.read_text())['projects']))
