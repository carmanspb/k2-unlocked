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
    # The Git protocol supplies compare-and-delete; REST deletion has no SHA precondition.
    env = dict(os.environ)
    index = int(env.get('GIT_CONFIG_COUNT', '0'))
    env['GIT_CONFIG_COUNT'] = str(index + 1)
    env[f'GIT_CONFIG_KEY_{index}'] = 'http.https://github.com/.extraheader'
    encoded = base64.b64encode(('x-access-token:' + token).encode()).decode()
    env[f'GIT_CONFIG_VALUE_{index}'] = 'AUTHORIZATION: basic ' + encoded
    env['GIT_TERMINAL_PROMPT'] = '0'
    subprocess.run(['git', 'push', '--porcelain', f'--force-with-lease={reference}:{expected_sha}',
                    remote or f'https://github.com/{repository}.git', ':' + reference],
                   env=env, capture_output=True, text=True, check=True)
