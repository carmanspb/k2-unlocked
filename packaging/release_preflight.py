"""Check new runtime requirements against the release channel's source branches."""

from functools import cache
import json
import os
import subprocess


def preflight(plan, projects, manifest, api, *, platform=None, token=None):
    from collect_release_requirements import requirements
    from release_inventory import inventory

    if token is not None:
        if not token:
            raise ValueError('Missing source preflight token')
        inventory(plan, projects, api)

    branch = 'main' if plan['channel'] == 'stable' else 'develop'
    selected = set(plan['components'])
    if plan['platform']:
        selected.add('k2-unlocked-platform')
    packages = manifest['packages'] if manifest else {}
    repositories = {name: project['repository'] for name, project in projects.items()}
    repositories['k2-unlocked-platform'] = 'carmanspb/k2-unlocked-platform'
    heads = {name: api(repositories[name], f'git/ref/heads/{branch}')['object']['sha']
             for name in sorted(selected)}

    @cache
    def contains(repository, ancestor, head):
        return ancestor == head or api(repository, f'compare/{ancestor}...{head}')['status'] in {
            'ahead', 'identical',
        }

    environment = {**os.environ, 'GH_TOKEN': token} if token else None
    issues = set()
    for project in plan['components']:
        repository = repositories[project]
        names = projects[project].get('services', [projects[project].get('package')])
        baselines = {packages[name]['source_commit'] for name in names if name in packages}
        # Only dependency-bearing merged PRs need an ancestry lookup. The Feed
        # still validates the exact selected artifacts and historical requirements.
        raw = subprocess.check_output(
            ['gh', 'api', '--paginate', f'repos/{repository}/pulls?state=closed&per_page=100',
             '--jq', '.[] | select(.merged_at and ((.body // "") | contains("Requires:"))) | @json'],
            text=True, env=environment,
        )
        for line in raw.splitlines():
            pull = json.loads(line)
            merged = pull['merge_commit_sha']
            if baselines and all(contains(repository, merged, baseline) for baseline in baselines):
                continue
            if not contains(repository, merged, heads[project]):
                continue
            for consumer, provider, number in requirements(repository, pull['number'], pull['body']):
                if repository.endswith('/k2-unlocked-print-watch'):
                    target = consumer.partition('/')[2] or 'k2-print-watch-model-bed-debris'
                    if target not in names:
                        continue
                provider_project, _, package = provider.partition('/')
                if provider_project not in repositories:
                    continue  # Legacy deployment prerequisites are validated by Package Feed.
                baseline = packages.get(package or provider_project, {})
                head = heads.get(provider_project) or baseline.get('source_commit')
                if not head and provider_project == 'k2-unlocked-platform':
                    head = (platform or {}).get('source', {}).get('source_commit')
                    if not head:
                        continue  # Older approved feeds rely on the Feed's Platform release lookup.
                upstream = repositories[provider_project]
                required = api(upstream, f'pulls/{number}')
                if not required['merged_at'] or not head or not contains(upstream, required['merge_commit_sha'], head):
                    source = f'{upstream} {branch}' if provider_project in selected else f'the approved {plan["channel"]} feed'
                    issues.add(f'{consumer} requires {provider} from {upstream}#{number}, which is missing from {source}.')
    if issues:
        raise ValueError('Release dependency preflight failed before component preparation.\n' + '\n'.join(sorted(issues)))
