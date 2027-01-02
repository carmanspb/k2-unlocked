"""Select full genuine nightly runs from effective Hardware Bus changes."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import nightly_coverage
import nightly_groups
import measured_mesh
import host_contracts

MODE = 'genuine-stock'
WEEK = timedelta(days=7)
SCHEMA = 1
WORKFLOW = '.github/workflows/nightly-klipper.yml'
SHA = re.compile(r'[0-9a-f]{40}')
DIGEST = re.compile(r'[0-9a-f]{64}')
BUS = 'carmanspb/k2-unlocked-hardware-bus'
POLICY = 'carmanspb/k2-unlocked-platform-services'
KLIPPER = 'carmanspb/k2-unlocked-klipper'
# The native daemon and its protocol/IPC client sources. Lab packaging, tests,
# experiments, docs and repository bookkeeping do not affect the shipped daemon.
BUS_FILES = {'Makefile', 'client/serial_485.py',
             'client/motor_pin_events.patch', 'client/box_cfs_lifecycle.patch'}
# Only the actual selected bus policy and OpenRC definition, never the other
# Platform Services components.
POLICY_FILES = {'openrc/k2-hardware-bus/init'}
# Direct hardware client, CFS protocol/lifecycle/authority, motor protection and
# the homing/Z-align call sites that acquire or use that authority.
KLIPPER_FILES = {f'klippy/extras/{name}' for name in (
    'serial_485.py', 'motor_control.py', 'motor_map.json',
    'box.py', 'box_addr.py', 'box_protocol.py', 'box_change.py', 'box_api.py',
    'external_rfid_reader.py', 'homing.py', 'k2_homing.py',
    'k2_homing_sequence.py', 'z_align.py')}
RECORD_NAME = re.compile(r'genuine-nightly-(attempt|qualified|incomplete)-([0-9]+)-([0-9]+)')


def included(repo, path):
    if repo == BUS:
        return (path.startswith('src/') or path in BUS_FILES
                or (path.startswith('client/k2_hardware_bus') and path.endswith('.py')))
    if repo == POLICY:
        return path in POLICY_FILES or path.startswith('services/k2-hardware-bus/')
    if repo == KLIPPER:
        return (path in KLIPPER_FILES or
                (path.startswith('klippy/extras/k2_hardware_bus') and path.endswith('.py')))
    raise ValueError(f'Unexpected nightly source repository: {repo}')


def selected_blobs(repo, tree):
    if tree.get('truncated') is not False or not isinstance(tree.get('tree'), list):
        raise ValueError(f'Incomplete source tree: {repo}')
    files = {}
    for item in tree['tree']:
        path = item['path']
        if not included(repo, path) or item['type'] == 'tree':
            continue
        if (item['type'] != 'blob' or not SHA.fullmatch(item['sha'])
                or item.get('mode') not in ('100644', '100755') or path in files):
            raise ValueError(f'Unverified relevant source file: {repo}/{path}')
        files[path] = (item['mode'], item['sha'])
    # Missing core dependencies must not be mistaken for an unchanged tree.
    required = {BUS: {'Makefile', 'src/main.c', 'src/ipc.c', 'src/protocol.c'},
                POLICY: POLICY_FILES | {'services/k2-hardware-bus/readiness-v1.conf',
                                        'services/k2-hardware-bus/recovery-v1.conf'},
                KLIPPER: {'klippy/extras/k2_hardware_bus_client.py',
                          'klippy/extras/serial_485.py', 'klippy/extras/motor_control.py',
                          'klippy/extras/box.py', 'klippy/extras/box_protocol.py'}}[repo]
    if not required <= files.keys():
        raise ValueError(f'Missing bus-facing source files: {repo}: {sorted(required - files.keys())}')
    return dict(sorted(files.items()))


def fingerprint(groups):
    if set(groups) != {BUS, POLICY, KLIPPER}:
        raise ValueError('Missing relevant source repository')
    payload = json.dumps(groups, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(payload).hexdigest()


def timestamp(value):
    time = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if time.tzinfo is None:
        raise ValueError('Naive nightly history time')
    return time.astimezone(timezone.utc)


def record_valid(record, run, artifact, now):
    match = RECORD_NAME.fullmatch(artifact['name'])
    if not match:
        raise ValueError('Unexpected nightly record artifact')
    kind, run_id, attempt = match.groups()
    if (record.get('schema') != SCHEMA or record.get('mode') != MODE
            or record.get('run_id') != int(run_id) or record.get('run_attempt') != int(attempt)
            or record.get('run_id') != run['id']
            or record.get('run_attempt') != run['run_attempt']
            or not DIGEST.fullmatch(record.get('fingerprint', ''))
            or record.get('status') != {'attempt': 'attempted', 'qualified': 'qualified',
                                      'incomplete': 'incomplete'}[kind]
            or record.get('suite') != 'nightly' or record.get('model') != 'all'
            or not isinstance(record.get('row_ids'), list)
            or type(record.get('row_count')) is not int or record['row_count'] <= 0
            or len(record['row_ids']) != record['row_count']
            or any(not isinstance(row, str) or not row for row in record['row_ids'])
            or len(set(record['row_ids'])) != record['row_count']
            or not isinstance(record.get('provenance'), dict)):
        raise ValueError('Invalid genuine nightly history record')
    provenance = record['provenance']
    if (fingerprint(provenance['relevant_blobs']) != record['fingerprint']
            or set(provenance['sources']) != {BUS, POLICY, KLIPPER}
            or any(not SHA.fullmatch(sha) for sha in provenance['sources'].values())
            or not SHA.fullmatch(provenance['assembly_commit'])
            or type(provenance.get('candidate')) is not int or provenance['candidate'] <= 0
            or type(provenance.get('candidate_artifact')) is not int or provenance['candidate_artifact'] <= 0):
        raise ValueError('Nightly record does not match exact relevant source provenance')
    when = timestamp(record['timestamp'])
    if not timestamp(run['created_at']) <= when <= now:
        raise ValueError('Nightly record time outside workflow interval')
    if record.get('diagnostic'):
        raise ValueError('Diagnostic candidate record cannot qualify regular nightly history')
    if kind == 'qualified' and (run.get('status') != 'completed'
                                  or run.get('conclusion') != 'success'
                                  or record.get('validate_result') != 'success'
                                  or record.get('validated_rows') != record['row_count']
                                  or not SHA.fullmatch(record.get('scribbler_revision', ''))
                                  or not DIGEST.fullmatch(record.get('candidate_zip_sha256', ''))
                                  or not DIGEST.fullmatch(record.get('hardware_bus_sha256', ''))
                                  or not DIGEST.fullmatch(record.get('host_contracts_sha256', ''))):
        raise ValueError('Qualified record lacks successful completed workflow')
    return record


def decide(event, current, attempted, qualified, now, history_problem=None):
    if event == 'workflow_dispatch':
        return True, 'manual override'
    if history_problem and attempted is None:
        return True, 'history unavailable; run rather than silently skip'
    if not attempted and not qualified:
        return True, 'no retained genuine qualification or attempt; initial/weekly full run'
    # Last effective signature, including a failed/partial attempt. A new
    # signature runs at the next scheduled opportunity, even within a week.
    latest = max((r for r in (attempted, qualified) if r),
                 key=lambda r: timestamp(r['timestamp']))
    if latest['fingerprint'] != current:
        return True, 'effective Hardware Bus inputs changed'
    weekly_due = not qualified or now - timestamp(qualified['timestamp']) >= WEEK
    if not weekly_due:
        if (not qualified or qualified['fingerprint'] != current
                or (attempted and timestamp(attempted['timestamp']) > timestamp(qualified['timestamp']))):
            return False, 'unchanged attempted inputs not qualified; manual override available'
        return False, 'unchanged inputs and full qualification less than seven days old'
    # An incomplete attempt never refreshes qualification. Avoid daily
    # repeated expensive retries for its unchanged signature; the next
    # automatic full attempt is due no later than seven days after it.
    if (attempted and attempted['fingerprint'] == current
            and now - timestamp(attempted['timestamp']) < WEEK):
        return False, 'weekly qualification overdue; unchanged recent attempt incomplete; manual override available'
    return True, 'weekly full genuine qualification due'


def gh_json(*args):
    return json.loads(subprocess.check_output(['gh', 'api', *args], text=True))


def gh_items(endpoint, field):
    # gh versions differ in --slurp support. The jq filter produces one
    # compact JSON object per item across paginated responses.
    output = subprocess.check_output(
        ['gh', 'api', '--paginate', endpoint, '--jq', f'.{field}[]'], text=True)
    return [json.loads(line) for line in output.splitlines() if line.strip()]


def source_tree(repo, commit):
    if not SHA.fullmatch(commit):
        raise ValueError(f'Expected exact source revision for {repo}')
    tree = gh_json(f'repos/{repo}/git/commits/{commit}')['tree']['sha']
    if not SHA.fullmatch(tree):
        raise ValueError(f'Expected exact source tree for {repo}')
    return selected_blobs(repo, gh_json(f'repos/{repo}/git/trees/{tree}?recursive=1'))


def component_source(candidate, key, repo):
    item = candidate['components'][key]
    commit = item['source_commit']
    selected = item.get('selected_source_commit')
    if (item['repository'] != repo or not SHA.fullmatch(commit)
            or (selected is not None and selected != commit)):
        raise ValueError(f'Unverified selected source: {key}')
    return commit


def history(repo, now, current_run):
    """Read recent exact main-nightly records, not other CI or old markers."""
    since = (now - timedelta(days=90)).strftime('%Y-%m-%d')
    # Query only the exact workflow, including a recently rerun older run.
    # Artifact creation time (not the run's first creation) establishes which
    # attempt or qualification really happened most recently.
    runs = [r for r in gh_items(
        f'repos/{repo}/actions/workflows/nightly-klipper.yml/runs?branch=main&created=%3E%3D{since}&per_page=100',
        'workflow_runs') if r['id'] != current_run]
    candidates = {'attempt': [], 'qualified': []}
    for run in sorted(runs, key=lambda r: timestamp(r['updated_at']), reverse=True):
        # A completed run's update time bounds its artifact creation time.
        # Once both latest record types are found, no older run can replace
        # them. If qualification is overdue, keep looking through retention.
        if (run.get('status') == 'completed' and all(candidates.values())
                and timestamp(run['updated_at']) < min(
                    max(choices, key=lambda choice: choice[0])[0] for choices in candidates.values())):
            break
        if run.get('path', '').split('@')[0] != WORKFLOW or run.get('head_branch') != 'main':
            raise ValueError('Unexpected history workflow identity')
        for artifact in gh_items(
                f"repos/{repo}/actions/runs/{run['id']}/artifacts?per_page=100", 'artifacts'):
            match = RECORD_NAME.fullmatch(artifact['name'])
            if match and match[1] in candidates:
                candidates[match[1]].append((timestamp(artifact['created_at']), run, artifact, int(match[3])))
    found = {}
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        for kind, choices in candidates.items():
            if not choices:
                continue
            _, run, artifact, run_attempt = max(choices, key=lambda choice: choice[0])
            # A malformed or inaccessible newest record cannot count as a
            # successful outcome. A later valid attempt supersedes it.
            try:
                if artifact['expired']:
                    raise ValueError('Expired recent history record')
                folder = Path(scratch) / str(artifact['id'])
                subprocess.run(['gh', 'run', 'download', str(run['id']), '-R', repo,
                                '--name', artifact['name'], '--dir', str(folder)],
                               check=True, stdout=subprocess.DEVNULL)
                payload = json.loads((folder / 'nightly-record.json').read_text())
                exact_run = (run if run_attempt == run['run_attempt'] else gh_json(
                    f"repos/{repo}/actions/runs/{run['id']}/attempts/{run_attempt}"))
                if exact_run.get('path', '').split('@')[0] != WORKFLOW or exact_run.get('head_branch') != 'main':
                    raise ValueError('Unexpected history workflow attempt identity')
                found[kind] = record_valid(payload, exact_run, artifact, now)
            except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
                problems.append(f'{kind}: {type(error).__name__}')
    return found.get('attempt'), found.get('qualified'), '; '.join(problems) or None


def write_outputs(values):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        for key, value in values.items():
            print(f'{key}={value}', file=output)


def diagnostic_ref(event, revision, pr_number):
    """An explicit manual same-repository PR head is diagnostic only."""
    if not revision and not pr_number:
        return ''
    if event != 'workflow_dispatch' or not SHA.fullmatch(revision) or not re.fullmatch(r'[1-9][0-9]*', pr_number):
        raise ValueError('Candidate emulator requires manual dispatch with exact SHA and PR number')
    record = gh_json(f'repos/carmanspb/scribbler/pulls/{pr_number}')
    if (record.get('state') != 'open' or record['head']['sha'] != revision
            or record['head']['repo']['full_name'] != 'carmanspb/scribbler'
            or record['base']['repo']['full_name'] != 'carmanspb/scribbler'):
        raise ValueError('Candidate must be the exact current head of a trusted Scribbler PR')
    return revision


def available_history(now, run_id):
    problem = None
    try:
        attempted, qualified, problem = history(os.environ['GITHUB_REPOSITORY'], now, run_id)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        # No unverified record may suppress a run. Keep diagnostics free of
        # command output or secrets.
        attempted = qualified = None
        problem = type(error).__name__
    return attempted, qualified, problem


def select(candidate_id, artifact_id, assembly_sha, revision, candidate_file):
    from profiles import matrix
    candidate = json.loads(Path(candidate_file).read_text())
    native = component_source(candidate, 'k2-unlocked-hardware-bus', BUS)
    policy = component_source(candidate, 'k2-unlocked-platform-services', POLICY)
    sources = {BUS: native, POLICY: policy, KLIPPER: revision}
    groups = {repo: source_tree(repo, commit) for repo, commit in sources.items()}
    current = fingerprint(groups)
    now = datetime.now(timezone.utc)
    run_id = int(os.environ['GITHUB_RUN_ID'])
    attempt = int(os.environ['GITHUB_RUN_ATTEMPT'])
    event = os.environ['GITHUB_EVENT_NAME']
    emulator = diagnostic_ref(event, os.environ.get('SCRIBBLER_CANDIDATE',''), os.environ.get('SCRIBBLER_PR',''))
    diagnostic = bool(emulator)
    attempted, qualified, problem = available_history(now, run_id)
    force = 'workflow_dispatch' if attempt > 1 else event
    run, reason = decide(force, current, attempted, qualified, now, problem)
    if diagnostic:
        run, reason = True, 'manual pinned Scribbler candidate; diagnostic only, no weekly qualification'
    row_ids = [r['id'] for r in matrix('all', 'guest', 'nightly')]
    row_count = len(row_ids)
    provenance = dict(candidate=int(candidate_id), candidate_artifact=int(artifact_id), assembly_commit=assembly_sha,
                      sources=sources, relevant_blobs=groups,
                      versions=candidate['version_inputs'], harness=os.environ['HARNESS'])
    record = dict(schema=SCHEMA, mode=MODE, run_id=run_id, run_attempt=attempt,
                  timestamp=now.isoformat(), fingerprint=current, row_count=row_count,
                  diagnostic=diagnostic, diagnostic_emulator=emulator,
                  suite='nightly', model='all', row_ids=row_ids,
                  status='attempted' if run else 'skipped', reason=reason,
                  event=event, provenance=provenance,
                  last_attempt=attempted['timestamp'] if attempted else None,
                  last_qualified=qualified['timestamp'] if qualified else None,
                  history_problem=problem)
    publish_selection(record, attempted, qualified, now)


def publish_selection(record, attempted, qualified, now):
    run = record['status'] == 'attempted'
    diagnostic, emulator = record['diagnostic'], record['diagnostic_emulator']
    run_id, attempt = record['run_id'], record['run_attempt']
    current, reason, problem = record['fingerprint'], record['reason'], record['history_problem']
    provenance = record['provenance']
    candidate_id, artifact_id, assembly_sha = (provenance[k] for k in ('candidate','candidate_artifact','assembly_commit'))
    native, policy, revision = (provenance['sources'][k] for k in (BUS,POLICY,KLIPPER))
    artifact = f"genuine-nightly-{'diagnostic-attempt' if diagnostic else 'attempt' if run else 'decision'}-{run_id}-{attempt}"
    Path('nightly-record.json').write_text(json.dumps(record, indent=2) + '\n')
    current_qualified = bool(qualified and qualified['fingerprint'] == current
                             and now - timestamp(qualified['timestamp']) < WEEK
                             and (not attempted or timestamp(qualified['timestamp']) >= timestamp(attempted['timestamp'])))
    write_outputs(dict(run=str(run).lower(), qualified=str(current_qualified).lower(),
                       reason=reason, fingerprint=current, diagnostic=str(diagnostic).lower(), emulator=emulator,
                       revision=revision, native=native, policy=policy, candidate=candidate_id, candidate_artifact=artifact_id,
                       assembly_commit=assembly_sha, artifact=artifact))
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
        print(f"**Genuine nightly:** {'run' if run else 'skip'} — {reason}.", file=summary)
        print(f"Relevant source fingerprint: `{current}` · candidate `{candidate_id}`.", file=summary)
        if problem:
            print(f'History unavailable: {problem}. No missing record counts as qualification.', file=summary)
        print(f"Last full attempt: {record['last_attempt'] or 'none'}; "
              f"last qualified: {record['last_qualified'] or 'none'}.", file=summary)
        if not run and not current_qualified:
            print('**Not qualified:** the latest selected inputs lack current successful '
                  'qualification. A skipped workflow does not mark success.', file=summary)


def verify_calibration_verdicts(rows, verdicts):
    # Each adaptive verdict must bind the very same measured producer
    # artifact. A valid count or a green case label is not sufficient.
    partition = nightly_groups.job_partition(rows)
    for name in ('plus','pro'):
        producer = verdicts[partition[name+'_producer']['id']].get('measured_mesh', {})
        digests = ('fingerprint','serial_sha256','profile_sha256')
        if (producer.get('role') != 'producer' or producer.get('proofs') != []
                or any(not DIGEST.fullmatch(producer.get(key,'')) for key in digests)):
            raise ValueError(f'Missing exact {name} measured calibration producer evidence')
        for row in partition[name+'_faults']:
            adaptive = verdicts[row['id']].get('measured_mesh', {})
            count = 2 if row.get('fault') in ('standby-crc','standby-mdly') else 1
            import refill_case
            bounds = (refill_case.LOWER, refill_case.UPPER) if row.get('refill') else ()
            if (adaptive.get('role') != 'adaptive' or any(adaptive.get(key) != producer[key] for key in digests)
                    or len(adaptive.get('proofs',[])) != count
                    or not all(measured_mesh.valid_adaptive_proof(proof, *bounds) for proof in adaptive['proofs'])):
                raise ValueError(f'Missing or mismatched measured adaptive proof: {row["id"]}')


def complete_proof(record, reports):
    from profiles import matrix
    from controller_evidence import verified
    from report import startup_result_verified, valid_trace
    import refill_case
    rows = matrix('all', 'guest', 'nightly')
    expected = {row['id']: row for row in rows}
    if (record.get('suite') != 'nightly' or record.get('model') != 'all'
            or record.get('row_count') != len(rows) or set(record.get('row_ids', [])) != set(expected)):
        raise ValueError('Cannot qualify an incomplete nightly matrix')
    files = {path.stem: path for path in Path(reports).glob('*.json')}
    if set(files) != set(expected):
        raise ValueError('Missing or unexpected full-nightly verdicts')
    revisions, archives, daemons = set(), set(), set()
    verdicts = {}
    for key, row in expected.items():
        verdict = json.loads(files[key].read_text())
        verdicts[key] = verdict
        if (verdict.get('passed') is not True or verdict.get('emulation_mode') != MODE
                or any(verdict.get(k) != v for k, v in row.items())
                or not verified(row, verdict.get('stock_controllers') or {})):
            raise ValueError(f'Unqualified genuine nightly row: {key}')
        if row.get('fault') == 'startup-owner-loss':
            result = verdict.get('fault_result') or {}
            if ((verdict.get('stock_controllers') or {}).get('scope') != 'startup-identity-no-motion-only'
                    or not valid_trace(row, verdict.get('topology') or {}, verdict.get('trace') or {})
                    or not startup_result_verified(row, result, result.get('startup_scope') or {})):
                raise ValueError(f'Unqualified startup owner-loss scope: {key}')
        if row.get('refill') and not refill_case.valid_receipt(verdict.get('refill_receipt', {})):
            raise ValueError(f'Missing exact source-refill receipt: {key}')
        revision = verdict.get('scribbler_revision', '')
        if not SHA.fullmatch(revision):
            raise ValueError(f'Missing exact emulator revision: {key}')
        revisions.add(revision)
        archive = verdict.get('versions', {}).get('zip_sha256', '')
        daemon = verdict.get('hardware_bus', {}).get('sha256', '')
        if not DIGEST.fullmatch(archive) or not DIGEST.fullmatch(daemon):
            raise ValueError(f'Missing exact candidate/daemon digest: {key}')
        archives.add(archive)
        daemons.add(daemon)
    if len(revisions) != 1 or len(archives) != 1 or len(daemons) != 1:
        raise ValueError('Full-nightly verdicts mix emulator, assembly or native daemon inputs')
    verify_calibration_verdicts(rows, verdicts)
    gaps = nightly_coverage.required_gaps(rows)
    if gaps:
        raise ValueError('Required historical coverage incomplete: ' + ', '.join(item['id'] for item in gaps))
    return dict(validated_rows=len(rows), scribbler_revision=revisions.pop(),
                candidate_zip_sha256=archives.pop(), hardware_bus_sha256=daemons.pop())


def finish(path, result, reports, host_path=None):
    record = json.loads(Path(path).read_text())
    if record.get('status') != 'attempted':
        raise ValueError('Cannot qualify an unverified full nightly attempt')
    proof_error = None
    if result == 'success':
        try:
            sources = record['provenance']['sources']
            expected = {'native': sources[BUS], 'policy': sources[POLICY], 'klipper': sources[KLIPPER]}
            if not host_path or not host_contracts.verify_artifact(host_path, expected):
                raise ValueError('Missing exact native host/application contract receipt')
            record['host_contracts_sha256'] = host_contracts.digest(host_path)
            record.update(complete_proof(record, reports))
        except (ValueError, TypeError, KeyError, OSError) as error:
            proof_error = str(error)
            result = 'unqualified-evidence'
            record['qualification_error'] = proof_error
    record['attempted_at'] = record['timestamp']
    record['timestamp'] = datetime.now(timezone.utc).isoformat()
    record['run_attempt'] = int(os.environ['GITHUB_RUN_ATTEMPT'])
    record['status'] = 'diagnostic' if record.get('diagnostic') else 'qualified' if result == 'success' else 'incomplete'
    if record.get('diagnostic'):
        record['qualification_scope'] = 'never updates main weekly qualification'
    record['validate_result'] = result
    Path('nightly-record.json').write_text(json.dumps(record, indent=2) + '\n')
    artifact = f"genuine-nightly-{record['status']}-{record['run_id']}-{record['run_attempt']}"
    write_outputs(dict(artifact=artifact))
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
        print(f"**Full genuine nightly:** {record['status']} (validation {result}).", file=summary)
        if result != 'success':
            print('No new weekly qualification. This attempt is retained for the retry policy.', file=summary)
        if proof_error:
            print(f'Qualification evidence failed: {proof_error}', file=summary)
    if proof_error:
        raise SystemExit('Full genuine nightly evidence was incomplete')


if __name__ == '__main__':
    if sys.argv[1] == 'select':
        select(*sys.argv[2:])
    elif sys.argv[1] == 'finish':
        finish(*sys.argv[2:])
    else:
        raise ValueError('Unknown nightly gate operation')
