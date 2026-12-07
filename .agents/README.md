# Shared K2 Unlocked operating rules

Find task-specific guidance in the [root AGENTS.md](../AGENTS.md).

## Before editing

- Verify the repository, remote, branch, and working tree. Preserve existing work and stage only files for the current task. Work on a task branch.
- Identify affected callers before changing an API, config field, macro, or artifact format. Verify compatibility with existing installations. Document migration and rollback for intentional breaks.
- Make routine implementation decisions. Ask the maintainer when a material choice about product behavior, compatibility, or migration remains unresolved. Get task-specific authorization for live printer operations. Preserve printer identity, calibration, user data, and recovery.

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
