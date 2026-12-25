"""Check selected source repositories before acquiring a release request."""
from collections import Counter
from functools import cache
import importlib.util
from pathlib import Path
import re
import subprocess


def stable_source(repository, sha, api):
    path = Path(__file__).resolve().parents[1] / '.release-tools/.github/actions/release-source/resolve.py'
    spec = importlib.util.spec_from_file_location('source_resolver', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.promotion_source(repository, sha, api)


def releases(repository, api):
    for page in range(1, 101):
        rows = api(repository, f'releases?per_page=100&page={page}')
        yield from rows
        if len(rows) < 100:
            return
    raise ValueError('Release inventory exceeds the pagination limit')


def inspect_drafts(rows, prefix, source):
    pattern = re.compile(re.escape(prefix) + r'\d+\.\d+\.\d+')
    versions = [row for row in rows if pattern.fullmatch(row['tag_name'])]
    counts = Counter(row['tag_name'] for row in versions)
    problems = [f'duplicate release {tag}' for tag, count in counts.items() if count > 1]
    for row in versions:
        if not row['draft']:
            continue
        tag = row['tag_name']
        if row['prerelease']:
            problems.append(f'{tag} is marked as a prerelease')
        elif row['target_commitish'] == source:
            print(f'{tag} matches the selected source. Exact asset verification is still required.')
        else:
            print(f'{tag} targets another commit. Preparation will verify whether the inputs allow reuse.')
    return problems


def inventory(plan, projects, api, resolve=stable_source):
    branch = 'main' if plan['channel'] == 'stable' else 'develop'
    selected = [projects[name] for name in plan['components']]
    if plan['platform']:
        selected.append({'repository': 'carmanspb/k2-unlocked-platform'})
    issues = []

    @cache
    def inspect(repo):
        workflow = api(repo, 'actions/workflows/prepare-release.yml')
        if workflow.get('state') != 'active':
            raise ValueError('prepare-release.yml is disabled')
        sha = api(repo, f'git/ref/heads/{branch}')['object']['sha']
        api(repo, f'contents/.github/workflows/prepare-release.yml?ref={sha}')
        if branch == 'main':
            return resolve(repo, sha, api), list(releases(repo, api))
        return sha, []

    for project in selected:
        repo = project['repository']
        try:
            source, rows = inspect(repo)
            print(f'Checked {repo} {branch} source {source}')
            issues.extend(f'{repo}: {reason}' for reason in
                          inspect_drafts(rows, project.get('tag_prefix', 'v'), source))
        except subprocess.CalledProcessError:
            issues.append(f'{repo}: check Actions, contents and PR read access and the selected branch/workflow')
        except ValueError as error:
            issues.append(f'{repo}: {error}')
    if issues:
        raise ValueError('Preparation preflight failed before dispatch.\n' + '\n'.join(sorted(set(issues))))
