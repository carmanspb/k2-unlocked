"""Combine reviewed release descriptions for the components in a signed feed."""

import re

DISTRIBUTION = 'carmanspb/k2-unlocked'
PLATFORM = 'carmanspb/k2-unlocked-platform'


def source_key(project):
    # Keep the original repository key for existing release checkpoints.
    return project['repository'] + ('-' + project['model'] if 'model' in project else '')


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
            found[source_key(project)] = selected['source_commit']
        elif name in feed.get('component_releases', {}):
            tag = feed['component_releases'][name]
            found[source_key(project)] = api(project['repository'], 'commits/' + tag)['sha']
    platform = recorded.get('platform', {})
    if platform.get('source_commit'):
        found[PLATFORM] = platform['source_commit']
    elif feed.get('platform_release'):
        found[PLATFORM] = api(PLATFORM, 'commits/' + feed['platform_release'])['sha']
    return found


def release_tags(feed, projects):
    feed = feed or {}
    tags = {source_key(project): feed['component_releases'][name]
            for name, project in projects.items() if name in feed.get('component_releases', {})}
    if feed.get('platform_release'):
        tags[PLATFORM] = feed['platform_release']
    return tags


def baseline(feed, projects, api):
    return {'tags': release_tags(feed, projects), 'sources': source_map(feed, projects, api)}


def release_payloads(feed, repository, tag, project):
    """Return the exact component bytes recorded in the signed feed."""
    recorded = feed.get('candidate_sources', {})
    if repository == PLATFORM:
        platform = recorded.get('platform', {})
        return {'rootfs.tar': platform['sha256']} if platform.get('sha256') else {}
    packages = recorded.get('packages', {})
    service_names = project.get('services')
    names = service_names if service_names is not None else [project['package']]
    entries = [packages.get(name, {}) for name in names]
    # A Services collection carries assets at their individual release versions.
    if not entries or any(entry.get('repository') != repository or not entry.get('asset')
                          or not entry.get('sha256')
                          or (service_names is None and entry.get('release_tag') != tag)
                          for entry in entries):
        return {}
    payloads = {entry['asset']: entry['sha256'] for entry in entries}
    return payloads if len(payloads) == len(entries) else {}


def exact_release(repository, tag, source, api, payloads=None):
    page = 1
    matches = []
    while True:
        releases = api(repository, f'releases?per_page=100&page={page}')
        matches.extend(release for release in releases if release['tag_name'] == tag)
        if len(releases) < 100:
            break
        page += 1
    if len(matches) != 1:
        raise ValueError(f'Expected one exact reviewed release for {repository} {tag}')
    release = matches[0]
    revision = (release['target_commitish'] if release['draft']
                else api(repository, 'commits/' + tag)['sha'])
    if revision != source:
        # CI-only changes may produce a new collection receipt for an unchanged
        # release. Require the old release to be on the selected source history
        # and every selected payload to have its exact immutable release digest.
        assets = release.get('assets', [])
        valid = bool(payloads) and all(
            re.fullmatch(r'[0-9a-f]{64}', checksum)
            and [asset.get('digest') for asset in assets if asset['name'] == name]
            == ['sha256:' + checksum]
            for name, checksum in payloads.items())
        if (not valid or not all(re.fullmatch(r'[0-9a-f]{40}', value) for value in (revision, source))
                or api(repository, f'compare/{revision}...{source}')['status'] not in {'ahead', 'identical'}):
            raise ValueError(f'Reviewed release does not match the selected source: {repository} {tag}')
    return release


def section(title, body):
    # Preserve reviewed prose, bullets, links and arbitrary nested headings.
    # Empty shared-template headings are useful when editing drafts, not to readers.
    body = re.sub(r'(?m)^<!-- k2-[^\n]* -->\s*$', '', body or '')
    body = re.sub(r'(?m)^---\s*\n\s*\*\*Full Changelog\*\*: [^\n]+\s*$', '', body)
    blocks = re.split(r'(?m)(^## [^\n]+\n)', body.strip() + '\n')
    lines = [blocks[0].strip()]
    for heading, content in zip(blocks[1::2], blocks[2::2]):
        if content.strip():
            lines.extend((heading.strip(), content.strip()))
    cleaned = '\n\n'.join(line for line in lines if line)
    cleaned = re.sub(r'(?m)^(#{1,5}) ', r'\1# ', cleaned)
    return f'## {title}\n\n{cleaned}'.rstrip() if cleaned else ''


def summary_item(section):
    """Select one complete reviewed user-facing item from a component section."""
    # Prefer the owner's existing Highlights/Summary over detailed categories.
    highlights = re.search(r'(?im)^### (?:Highlights|Summary)\s*\n(.*?)(?=^#{1,3} |\Z)',
                           section, flags=re.S)
    candidates = (highlights[1], section) if highlights else (section,)
    for candidate in candidates:
        text = re.sub(r'<!--.*?-->', '', candidate, flags=re.S)
        items = re.split(r'(?m)\n\s*\n|(?=^[-*+]\s+)', text)
        for item in items:
            lines = [line.strip() for line in item.splitlines()
                     if line.strip() and not line.lstrip().startswith(('#', '>', '---', '**Full Changelog**'))]
            if lines:
                value = re.sub(r'^[-*+]\s+', '', ' '.join(lines))
                if value:
                    return value
    return ''


def release_summary(sections):
    """Build initial highlights automatically from the reviewed breakdown."""
    items = []
    for section in sections:
        item = summary_item(section)
        if not item or item in items:
            continue
        candidate = '\n'.join('- ' + value for value in [*items, item])
        if len(candidate.encode('utf-16-le')) // 2 > 1200:
            continue
        items.append(item)
        if len(items) == 6:
            break
    return '## Summary\n\n' + '\n'.join('- ' + item for item in items) if items else ''


def generate(feed, previous, distribution_notes, projects, api):
    tags = release_tags(feed, projects)
    sources = source_map(feed, projects, api)
    by_source = {source_key(project): project for project in projects.values()}
    sections = [section('K2 Unlocked', distribution_notes)]
    order = [PLATFORM, 'carmanspb/k2-unlocked-platform-services',
             *sorted(set(tags) - {PLATFORM, 'carmanspb/k2-unlocked-platform-services'})]
    for key in order:
        if key not in tags:
            continue
        tag = tags[key]
        old_tag = previous['tags'].get(key)
        if old_tag == tag or (not old_tag and previous['sources'].get(key) == sources[key]):
            continue
        project = by_source.get(key, {})
        repository = project.get('repository', key)
        release = exact_release(repository, tag, sources[key], api, release_payloads(feed, repository, tag, project))
        display = key.split('/')[1].removeprefix('k2-unlocked-').replace('-', ' ').title()
        if tag.startswith('bed-debris-v'):
            display = 'Print Watch Bed Debris'
        sections.append(section(f'{display} — {tag}', release.get('body')))
    summary = release_summary(sections)
    return '\n\n'.join(part for part in [summary, *sections] if part) + '\n'
