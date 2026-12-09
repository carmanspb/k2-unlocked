# Pull request policy

Use this guide to submit changes to K2 Unlocked. Read the
[contribution guide](../../CONTRIBUTING.md) before starting.

## Contribution workflow

1. Create a task branch from the latest `develop` and keep your changes focused.
2. Update affected documentation and run relevant tests. For documentation-only
   changes, check links, accuracy, whitespace, and
   [privacy](documentation-privacy.md).
3. Open a PR against `develop` using the [PR template](../../.github/pull_request_template.md).
   For stacked PRs, target the dependency branch and identify it in the description.
4. Address review feedback and rerun affected checks before requesting another review.
5. The owner reviews and merges the PR. Only the owner promotes `develop`
   to `main` through a separate PR.

Follow the component's contribution requirements when working in another repository.

## Branch and PR naming

Use a lowercase, hyphenated name with a prefix that matches your work:

| Work type | Branch example |
| --- | --- |
| Feature or improvement | `feat/cfs-slot-preview` |
| Bug fix | `fix/camera-reconnect` |
| Documentation | `docs/firmware-layout` |
| Repository and CI | `repo/align-agent-guidance` |
| Internal maintenance | `maint/update-camera-dependency` |

For issue-linked fixes, include the issue in the branch name (for example,
`fix/42-camera-reconnect` or `fix/k2-unlocked-42-camera-reconnect`).
Link the issue in the PR body; leave closure to the maintainer. Avoid renaming
existing PR branches or including release versions in branch names.

### Conventional PR titles

Follow the [shared PR title rules](../../.agents/pr-writing.md#title).
Use a Conventional Commit title such as `fix(camera): Restore preview after
reconnecting`. Choose the prefix by the actual user-visible outcome. Keep your
title within approximately 72 characters and put issue numbers and release
versions in the PR description.

## User-facing release notes

The shared renderer categorizes PRs by conventional titles, not labels.
`feat:`, `fix:`, and `perf:` generate features, bug fixes, and improvements.
Breaking markers take precedence. Internal changes and promotion PRs are
excluded. See the [release notes review step](../release-orchestration/release.md#step-1-review-and-edit-component-draft-release-notes) for the editorial
workflow.

Use the repository's allowed merge method into `develop`, preserving
conventional commit subjects. Promote `develop` to `main` with a merge commit
titled `chore: promote develop to main`.

## PR format

Fill in the [PR template](../../.github/pull_request_template.md):

- **Summary:** Explain the problem, solution, and user impact.
- **Key Changes:** Summarize the important changes and rationale.
- **Testing & Verification:** Report actual results and remaining gaps.
  Include relevant hardware and firmware scope and manual test steps.
- **Screenshots / Screen Recordings:** Include sanitized UI evidence when available; otherwise note any visual testing gap.
- **Risks & Deployment Notes:** Explain compatibility, migration, rollout,
  rollback, and required user actions. For breaking changes, identify affected
  users and upgrade steps. Omit if not applicable.

Remove unused sections and placeholders. Report only checks you completed;
code review does not replace hardware validation.

## Review follow-up loop

Respond to review findings in their original threads. Push validated fixes
before resolving them. Explain disputed findings with evidence and leave
unverified concerns open. The owner merges after reviewing the final changes
and checks.

For changes to contribution policy or branch protections, get owner review.
See [repository protection](repository-protection.md) for enforcement details.
