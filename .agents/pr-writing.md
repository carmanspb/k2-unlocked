# PR writing

## Branch naming

Choose the prefix by the main outcome; use a lowercase, hyphenated description.

| Prefix | Use for | Example |
| --- | --- | --- |
| `feat/` | New or improved user-facing behavior | `feat/cfs-slot-preview` |
| `fix/` | Bugs and regressions | `fix/camera-reconnect` |
| `docs/` | Documentation-only work | `docs/firmware-layout` |
| `repo/` | Agent guidance, contributor workflows, repository setup, and CI | `repo/align-agent-guidance` |
| `maint/` | Internal maintenance, dependencies, refactoring, and tests | `maint/update-camera-dependency` |

For an issue-linked fix, use `fix/42-camera-reconnect` or
`fix/k2-unlocked-42-camera-reconnect` for another repository. Link the issue
plainly in the PR body; leave issue closure to the owner. Keep release versions
out of task branch names. Do not rename branches used by existing PRs.

## Classify

Read the diff and validation results. Choose one primary GitHub label by the
actual impact on printer owners, not the files changed.

| Label | Release section | Use for |
| --- | --- | --- |
| `breaking-change` | 🚨 Breaking Changes | Changed compatibility, removed behavior, or required upgrade action |
| `feature` | ✨ New Features | Adds a user-facing capability that was previously unavailable |
| `enhancement` | ⚡ Improvements | Improves an existing capability that already works as expected |
| `bug` | 🐛 Bug Fixes | Corrects existing user-visible behavior that deviates from its expected behavior |
| `documentation` | Excluded | Documentation only |
| `repository` | Excluded | Agent guidance, repository settings, contributor workflows |
| `ci` | Excluded | Build and CI administration |
| `testing` | Excluded | Tests only |
| `refactoring` | Excluded | Internal restructuring |
| `dependencies` | Excluded | Routine dependency updates |
| `maintenance` | Excluded | Other internal upkeep |
| `skip-changelog` | Excluded | Promotion PRs and duplicate release entries |

- Breaking changes take precedence over other user-facing categories.
- Before applying `bug`, identify what users could reasonably expect and how
  the previous behavior failed that expectation. Use evidence such as a
  documented behavior, an established workflow, or a regression from an
  earlier release. Camera preview failing to reconnect as expected is a bug.
  Making a working reconnect faster is an enhancement. Adding a camera
  preview to a screen that previously had none is a feature.
- If a dependency, config, or refactoring change delivers a verified benefit,
  use its user-facing category. Related docs and tests do not change that category.
- Split unrelated work where practical. Do not combine included and excluded
  classification labels: an excluded label suppresses the entire PR.
- Apply the label in GitHub and verify it before handoff. Report missing
  labels or access instead of guessing. Reclassify when scope changes.

## Title

GitHub uses the PR title as the entry text for eligible merged PRs in
[generated release notes](release-notes.md). If the PR has a user-facing
classification, write the title so a printer owner can understand what changed
without opening the PR. Name the affected feature or behavior and, when it
helps explain the change, state the benefit or the condition that triggers it.

Use a Conventional Commit title such as `fix(camera): Restore preview after
reconnecting`. Use an optional component scope and keep the description
understandable to a printer owner. Aim for 72 characters or fewer. Keep issue
references and release versions in the PR body.

| Prefix | Version signal | Use |
| --- | --- | --- |
| `feat:` | Minor | New functionality |
| `fix:` | Patch | Bug fixes |
| `perf:`, `build:`, `refactor:`, `chore:` | Patch | Other shipped changes |
| `docs:`, `ci:`, `test:`, `style:` | Path-dependent | Documentation and internal work |
| A type or scope followed by `!` | Major | Breaking changes |

Use `build:` when build or dependency work changes shipped payloads. The
calculator uses payload paths to exclude documentation-only changes. Any
commit that changes relevant build inputs can select a patch, regardless of
its type. Breaking markers take precedence over internal prefixes. Keep the existing primary label for the approved
release notes category. A breaking change also needs a `BREAKING CHANGE:`
footer explaining the upgrade action in the commit body.

Squash feature PRs into `develop` with the PR title as the commit subject and
the relevant PR description in the body. Promote `develop` to `main` with a
merge commit so the original version signals remain in history. Use
`chore: promote develop to main` and `skip-changelog` for promotion PRs.
Respect a fork's upstream synchronization requirements.

The shared notes renderer removes the prefix for user-facing entries. Existing
historical PRs and commits keep their original names. Each repository starts
semantic versioning at an owner-selected baseline. Kernel versions stay in
`kernel/VERSION`. Platform major changes require explicit owner selection.

Before publishing or handing off the PR, check the title against the final
diff and primary label. Update the title if the outcome changes during review.

Examples are illustrative; do not invent benefits or capabilities. Use measured
performance numbers only with evidence. Internal PRs still need descriptive
titles. Follow required target repository title and branch syntax; if it
differs, put the release-ready wording in the summary.

## Description

Use the target repository's PR template ([distribution template](../.github/pull_request_template.md)).
Use `humanizer` where available. Keep technical facts and remove unused
sections, rows, and placeholders. Leave the description unsigned.

| Section | Include |
| --- | --- |
| Summary | Problem and solution; practical outcome, plain Related Issue link if one exists, and this PR's role in linked changes |
| Key Changes | Main changes in past tense, including behavior, interfaces, rationale, and decisions; not a line-by-line diff |
| Testing & Verification | Applicable checks and results; reproducible manual steps and hardware/firmware scope as relevant; material gaps and checks needed to close them |
| Screenshots / Screen Recordings | Sanitized before/after UI evidence reviewers can access. Omit if unavailable; record any material visual verification gap in Testing & Verification |
| Risks & Deployment Notes | Material compatibility, migration, environment variables, rollout, rollback, PR dependencies, or required maintainer actions. For breaking changes, name affected users and required upgrade action. Include verification gaps here only if release depends on them; omit when empty |

Mark a check complete only after it passes. State relevant checks not run.
Code review is not hardware validation. For docs-only work, report applicable
link, consistency, and privacy checks instead of irrelevant runtime tests.

Keep prose concise, specific, and factual. Omit invented evidence, filler,
duplicate points, unrelated findings, speculative risks, raw tool output,
investigation transcripts, private chat references, tool limitations, and
boilerplate asking the owner to review or merge.
Follow the [privacy policy](../docs/development/documentation-privacy.md).

### Cross-project release dependencies

When your change requires a change from another K2 Unlocked repository, add one
`Requires:` line per required change under **Risks & Deployment Notes** in the
consuming PR description. Use the exact repository names and the provider's PR
number.

```text
Requires: k2-unlocked-moonraker -> k2-unlocked-klipper#123
```

If either repository produces multiple packages, identify the affected package
with `repository/package`.

```text
Requires: k2-unlocked-touchscreen -> k2-unlocked-platform-services/k2-system#456
```

Use these declarations for changes the consumer needs to work. Keep related
PRs and optional integrations as ordinary links. Declare a requirement when
your PR introduces it. Routine version bumps and unchanged dependencies need
no new declaration. The planned component release workflow will generate
dependency metadata from merged PR descriptions at release time.
