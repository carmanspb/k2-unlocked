"""Render combined notes from the exact sources included in full firmware."""

from subprocess import CalledProcessError

DISTRIBUTION = 'carmanspb/k2-unlocked'
PLATFORM = 'carmanspb/k2-unlocked-platform'


def source_map(feed, projects, api):
    if not feed:
        return {}
    if '_source_revisions' in feed:
        return dict(feed['_source_revisions'])
    recorded = feed.get('candidate_sources', {})
    packages = recorded.get('packages', {})
    found = {}
    for name, project in projects.items():
        names = project.get('services', [project.get('package')])
        sources = [packages[package].get('candidate_source') for package in names if package in packages]
        selected = next((source for source in sources if source is not None), None)
        if selected is not None:
            if any(source != selected for source in sources):
                raise ValueError('Combined notes require one exact component collection source')
            found[project['repository']] = selected['source_commit']
        elif name in feed.get('component_releases', {}):
            tag = feed['component_releases'][name]
            found[project['repository']] = api(project['repository'], 'commits/' + tag)['sha']
    platform = recorded.get('platform', {})
    if platform.get('source_commit'):
        found[PLATFORM] = platform['source_commit']
    elif feed.get('platform_release'):
        found[PLATFORM] = api(PLATFORM, 'commits/' + feed['platform_release'])['sha']
    return found


def contains(repository, older, newer, api):
    if older == newer:
        return True
    try:
        return api(repository, f'compare/{older}...{newer}')['status'] in {'ahead', 'identical'}
    except CalledProcessError as error:
        # Historical PRs can belong to a disconnected predecessor of this repository.
        message = error.stderr or ''
        if (f'No common ancestor between {older} and {newer}' in message
                and '(HTTP 404)' in message):
            return False
        raise


def pull_requests(repository, api):
    page = 1
    while True:
        rows = api(repository, f'pulls?state=closed&per_page=100&page={page}')
        yield from rows
        if len(rows) < 100:
            return
        page += 1


def included_changes(repository, previous, current, renderer, api):
    if previous == current:
        return []
    result = []
    display = repository.split('/')[1].removeprefix('k2-unlocked-').replace('-', ' ').title()
    if repository == DISTRIBUTION:
        display = 'K2 Unlocked'
    for pull in pull_requests(repository, api):
        if not pull.get('merged_at'):
            continue
        commit = pull['merge_commit_sha']
        if not contains(repository, commit, current, api):
            continue
        if previous and contains(repository, commit, previous, api):
            continue
        title = ' '.join(pull['title'].splitlines())
        header = renderer.COMMIT_HEADER.fullmatch(title)
        # Put the component name inside the conventional header's description.
        # The shared renderer must see the original kind, scope, breaking marker and body.
        prefix = title[:header.start('title')] if header else ''
        description = header['title'] if header else title
        url = pull.get('html_url') or f"https://github.com/{repository}/pull/{pull['number']}"
        reference = f" ([#{pull['number']}]({url}))"
        result.append({**pull, 'title': prefix + display + ': ' + description + reference})
    return result


def generate(current_feed, previous_feed, distribution_source, previous_distribution_source,
             tag, previous_root_tag, projects, renderer, api):
    current = source_map(current_feed, projects, api)
    previous = source_map(previous_feed, projects, api)
    current[DISTRIBUTION] = distribution_source
    if previous_distribution_source:
        previous[DISTRIBUTION] = previous_distribution_source
    changes = []
    for repository, source in sorted(current.items()):
        rows = included_changes(repository, previous.get(repository), source, renderer, api)
        for row in sorted(rows, key=lambda pull: pull['number']):
            changes.append({**row, 'number': len(changes) + 1})
    return renderer.render(renderer.TEMPLATE.read_text(), changes, DISTRIBUTION,
                           tag, previous_root_tag or '', '')
