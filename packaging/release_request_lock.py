"""Remove an owned release request only if its exact commit still matches."""

import base64
import os
import re
import subprocess


def delete_owned_ref(repository, refname, expected_sha, token, *, remote=None):
    reference = refname if refname.startswith('refs/') else 'refs/' + refname
    if (not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository)
            or not re.fullmatch(r'refs/heads/repo/release-request-[1-9][0-9]*', reference)
            or not re.fullmatch(r'[0-9a-f]{40}', expected_sha) or not token):
        raise ValueError('Expected one exact owned release request reference and token')
    _delete_refs(repository, {reference: expected_sha}, token, remote=remote)


def delete_completed_refs(repository, references, token, *, remote=None):
    """Atomically remove only exact internal references belonging to one request."""
    pattern = re.compile(r'refs/heads/repo/(?:release-request-([1-9][0-9]*)|'
                         r'release-finalized-([1-9][0-9]*)|'
                         r'release-finalization-([1-9][0-9]*)/a-[1-9][0-9]*-[1-9][0-9]*/'
                         r'p-(?:[0-9a-f]{40}|none)/n-[1-9][0-9]*-[1-9][0-9]*)')
    normalized = {name if name.startswith('refs/') else 'refs/' + name: sha
                  for name, sha in references.items()}
    matches = [pattern.fullmatch(name) for name in normalized]
    ids = {next(group for group in match.groups() if group) for match in matches if match}
    if (not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository)
            or not normalized or not all(matches) or len(ids) != 1 or not token
            or not all(re.fullmatch(r'[0-9a-f]{40}', sha) for sha in normalized.values())):
        raise ValueError('Expected exact completed release references for one request')
    _delete_refs(repository, normalized, token, remote=remote)


def _delete_refs(repository, references, token, *, remote=None):
    # The Git protocol supplies compare-and-delete; REST deletion has no SHA precondition.
    env = dict(os.environ)
    index = int(env.get('GIT_CONFIG_COUNT', '0'))
    env['GIT_CONFIG_COUNT'] = str(index + 1)
    env[f'GIT_CONFIG_KEY_{index}'] = 'http.https://github.com/.extraheader'
    encoded = base64.b64encode(('x-access-token:' + token).encode()).decode()
    env[f'GIT_CONFIG_VALUE_{index}'] = 'AUTHORIZATION: basic ' + encoded
    env['GIT_TERMINAL_PROMPT'] = '0'
    subprocess.run(['git', 'push', '--porcelain', '--atomic',
                    *(f'--force-with-lease={name}:{sha}' for name, sha in references.items()),
                    remote or f'https://github.com/{repository}.git',
                    *(':' + name for name in references)],
                   env=env, capture_output=True, text=True, check=True)
