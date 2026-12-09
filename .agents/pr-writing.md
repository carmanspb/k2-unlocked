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

## Title

Use a Conventional Commit title, with an optional scope, such as
`fix(camera): Restore preview after reconnecting`. Choose the prefix by the
actual outcome shown in the diff and validation results, not the files changed.
The title determines the release notes category; conventional commit subjects
and payload changes determine semantic versioning. Do not apply or create release classification labels. Labels used for unrelated issue tracking do not affect versioning or release notes.

Use the following prefixes:

| Prefix | Version signal | Release notes | Use for |
| --- | --- | --- | --- |
| `feat:` | Minor | ✨ New Features | A user-facing capability that was previously unavailable |
| `fix:` | Patch | 🐛 Bug Fixes | Corrected behavior or regressions |
| `perf:` | Patch | ⚡ Improvements | Improvements to existing functionality |
| `build:` | Patch when shipped | Excluded | Build or dependency changes affecting shipped payloads |
| `refactor:` | Patch when shipped | Excluded | Internal code restructuring |
| `chore:` | Patch when shipped | Excluded | Internal maintenance and release promotion |
| `ci:` | Path-dependent | Excluded | CI/CD automation and repository administration |
| `docs:` | Path-dependent | Excluded | Documentation |
| `test:` | Path-dependent | Excluded | Tests |
| `style:` | Path-dependent | Excluded | Formatting without behavior changes |
| Type or scope followed by `!`, or `BREAKING CHANGE:` footer | Major | 🚨 Breaking Changes | Changed compatibility, removed behavior, or required upgrade action |

Breaking changes take precedence over all other categories. For a breaking
change, use a title such as `feat(config)!: Change the configuration format`
and include a `BREAKING CHANGE:` footer in the commit body and PR description
explaining the required upgrade action. Platform major releases require explicit
owner selection. Kernel versions remain in `kernel/VERSION`.

- Classify by verified user impact. Camera preview failing to reconnect as
  expected is a bug fix. Improving a working reconnect is an improvement.
  Adding preview to a screen that previously had none is a feature.
- If dependency, configuration, or refactoring work delivers a verified
  user-facing benefit, use its user-facing prefix. Related docs and tests do
  not change that category.
- Build detection is path-based, not title-based. Documentation-only changes
  are excluded from payload version calculation; relevant build input changes
  can select a patch even when the title uses an internal prefix.
- Aim for 72 characters or fewer. Name the affected behavior and practical
  result. Keep issue references and release versions in the PR body.
- Preserve conventional commit subjects and breaking-change footers when
  merging into `develop`, using the target repository's allowed merge method.
  Promote `develop` to `main` with a merge commit titled
  `chore: promote develop to main`. Promotion itself is excluded from release
  notes. Respect upstream synchronization requirements in forks.

The shared [release notes renderer](release-notes.md) strips conventional
prefixes from user-facing entries. Historical unprefixed PR titles remain
eligible as features; do not rewrite historical PRs or commits. Each repository
starts semantic versioning from an owner-selected baseline.

Before handoff, check the title against the final diff and correct it if the
outcome changes during review. Use measured performance figures only with
evidence. Internal PRs still need descriptive titles.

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

Use `Requires:` for runtime or version compatibility dependencies between
installable packages. Add one line per required change under **Risks & Deployment
Notes** in the consuming PR description. Use the exact repository names and the
provider's PR number. The dependency collector uses these declarations to build
the APK dependency map.

```text
Requires: k2-unlocked-moonraker -> k2-unlocked-klipper#123
```

If either repository produces multiple packages, identify the affected package
with `repository/package`.

```text
Requires: k2-unlocked-touchscreen -> k2-unlocked-platform-services/k2-system#456
```

Name the consumer service as well when Platform Services consumes a dependency.
Do not use its aggregate repository name as an installable package.

For shared Actions, build tooling, workflow rollout, or repository setup, use
ordinary deployment links instead:

```markdown
Deployment prerequisite: [Shared preparation workflow](https://github.com/carmanspb/k2-unlocked-package-feed/pull/47).
```

These links identify implementation prerequisites before a workflow runs; they
are not APK dependencies. Keep optional integrations as ordinary links too.
Declare a runtime requirement when your PR introduces it. Routine version bumps
and unchanged dependencies need no new declaration. The collector generates
current dependency metadata from the merged PR descriptions during preparation.
