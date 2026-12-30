# Shared K2 Unlocked operating rules

Find task-specific guidance in the [root AGENTS.md](../AGENTS.md).

## Before editing

- Verify the repository, remote, branch, and working tree. Preserve existing work and stage only files for the current task. Work on a task branch.
- Identify affected callers before changing an API, config field, macro, or artifact format. Verify compatibility with existing installations. Document migration and rollback for intentional breaks.
- Make routine implementation decisions. Ask the maintainer when a material choice about product behavior, compatibility, or migration remains unresolved. Get task-specific authorization for live printer operations. Preserve printer identity, calibration, user data, and recovery.

## SSH access during firmware testing

- On the maintainer's test printer, K2 Unlocked generates a new SSH server
  host key on a fresh installation. Switching back to stock Creality exposes
  Creality's separate, normally unchanged host key at the same address.
  A host-key mismatch after an authorized install or boot switch is therefore
  expected, but does not itself prove which system is running.
- Use the maintainer-approved username and password for this printer rather
  than assuming that an SSH client key will be authorized in both systems.
  Do not install persistent client keys unless requested. Obtain credentials
  through the approved private mechanism; never commit or log them.
- Distinguish client authentication from server identity verification. Keep
  separate known-host records for the two boot environments when possible.
  Confirm a newly generated host fingerprint against a trusted record or
  console before accepting it; do not disable host-key checks globally or
  silently accept an unexplained change.
- After connecting, verify the running kernel and boot identity with
  read-only commands before taking any authorized action. Do not initiate
  a firmware trial solely to resolve an SSH warning.

## Choose a checkout and branch

- Start in the primary checkout. Before switching branches or asking for a
  separate worktree, inspect `git status --short --branch` and
  `git worktree list`. For an existing task branch, fetch its remote, compare
  local HEAD with the remote branch, and check the associated PR and its head
  on GitHub. Confirm whether the new request continues that work.
- For follow-up on an existing PR, reuse its task branch and checkout if
  available. If another task is actively using that checkout, coordinate with
  the owner before changing it.
- For unrelated work, reuse the primary checkout if it is clean and idle. A
  prior PR may still be open if its pushed head contains all the local commits.
  Keep that branch for review fixes, switch to the appropriate base,
  fast-forward it from the fetched remote, and create a fresh task branch.
  Follow the repository's PR base rules.
- If you find staged, unstaged, or untracked changes, unpublished task commits,
  a checkout still in use, or a base that cannot be synced safely, report the
  specific blocker before switching branches or removing anything. Preserve the
  work and ask the owner how to proceed. Create a separate worktree only at
  the owner's request.
- If a previous task was merged, follow the
  [post-merge cleanup instructions](pr-review.md#after-merge) when it is safe
  to do so. Preserve branches for PRs closed without merging until the owner
  confirms they can be discarded.

## Keep the change focused

- Reuse existing code where it fits. Explain why a dependency change is needed and check supported runtimes and release builds.
- In forks, keep generally useful fixes and their tests in self-contained commits apart from K2-specific integration, packaging, and release changes. Flag these commits to the owner. Prepare an upstream branch or draft an upstream PR only at the owner's explicit request. Follow upstream contribution rules and get explicit authorization before opening the PR.
- Reuse `.gitignore` rules. Add narrow entries for recurring generated files. Keep required source and fixtures tracked. Keep credentials and private printer data out of the checkout. Inspect `git status --short` and `git diff --cached` before committing.
- Follow the [privacy policy](../docs/development/documentation-privacy.md) when sharing evidence.

## License notices and attribution

- Before importing or adapting material, verify the upstream license and
  file-specific terms. Ask the maintainer if reuse permission is unclear.
- Keep required copyright, license, and attribution notices. Omit optional
  license mentions. Use the repository or package `LICENSE` or `NOTICE` file
  when allowed, without duplicating notices in headers.
- Mark or describe changes to imported material as the license requires, in
  the location it specifies.
- Add a header only when the license or an explicit repository rule requires
  it. Never copy a header from a neighboring file just because it looks similar.
- In a required header, give the exact license (use SPDX where allowed), keep
  required notice text, and add `Source:` with the full repository URL. Use the
  upstream URL for imports and the originating K2 Unlocked URL for original work.
- In your handoff to the maintainer, list imported or adapted files, their
  upstream source and license, and any license notices you added, updated,
  or removed. Keep this report out of the PR description unless requested.

## GitHub comments

Start agent-authored GitHub comments and replies, including inline review
replies, with 🤖 on its own line. Leave PR descriptions unsigned. Codex review
requests are the exception. Post exactly `@codex review`.
