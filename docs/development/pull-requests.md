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

Write a short, past-tense title that describes the outcome,
such as **Restored camera preview after reconnecting**. Aim for 72 characters
or fewer. Omit category prefixes, issue numbers, and release versions.
Follow any required title or branch syntax in the target repository; include
release-ready wording in the summary if the title syntax differs.

## User-facing release notes

Choose one primary label based on the impact of your PR:

| Label | Release notes |
| --- | --- |
| `breaking-change` | 🚨 Breaking Changes |
| `feature` | ✨ New Features |
| `enhancement` | ⚡ Improvements |
| `bug` | 🐛 Bug Fixes |
| `documentation`, `repository`, `ci`, `testing`, `refactoring`, `dependencies`, `maintenance` | Excluded |
| `skip-changelog` | Excluded (promotion or duplicate entries) |

Breaking changes take precedence. Classify by the user-visible outcome,
not the files changed: for example, a dependency update that fixes a crash
is a bug fix. Do not combine included and excluded classification labels.
If you cannot apply a label, ask a maintainer.

Keep user-facing titles suitable for release notes. Describe the verified
benefit, not implementation details. See the [release notes guide](release-notes.md)
for how releases are assembled.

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
