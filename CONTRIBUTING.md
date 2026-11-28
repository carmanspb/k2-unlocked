# Contributing

Start with the [repository layout](docs/development/repository-layout.md). Contribute to the repository that owns the behavior; this repository assembles the distribution and its approved releases. Discuss substantial changes in an issue before implementation.

## Bugs and issue ownership

Search the owning repository for existing reports, then follow the [bug and issue-routing policy](docs/development/bug-reports.md). Report a Fluidd bug in `k2-unlocked-fluidd`, for example, rather than treating the distribution repository as a shared inbox. If the owner is unclear, open a triage report here with the evidence gathered so far.

Agents may transfer clearly misfiled issues between the owner's K2 Unlocked repositories using the owner's access. Do not transfer or create reports upstream without explicit owner instruction. Prefer GitHub's transfer operation so the author and discussion stay attached to the report. Preserve third-party titles and descriptions, including headings; add clarifications in comments. Confirm the destination and visibility first; the policy covers unsupported transfers and duplicate reports.

## Changes and pull requests

- Read the target repository's `AGENTS.md`, contribution guide, and build/test instructions before editing. Preserve upstream license and copyright notices.
- Work on a task branch. Keep the fix in its owning repository; link component and distribution PRs when a release pin or integration change is also needed.
- Follow the [PR format and review loop](docs/development/pull-requests.md): past-tense titles, the agreed template, appropriate validation, delayed review checks, and individual replies/resolution for addressed findings.
- Run `humanizer` on the final text and keep it concise and specific. Follow the [privacy policy](docs/development/documentation-privacy.md) for reports, examples, logs, screenshots, and artifacts.
- Only the human owner merges. Component repositories can have stricter protection than this distribution repository; never assume the main project's emergency bypass applies elsewhere.

## Validation and releases

Use the owning component's actual checks; a touchscreen build command is not a distribution build command. Separate automated/simulator results from live printer testing. Live changes require task-specific authorization, and new motion, heater, cutter, or CFS behavior must not run unattended.

Components build and test their packages. The distribution selects exact versions, checksums, and compatible configurations, then validates the assembled release. Installed printers follow approved K2 Unlocked OTA releases, not upstream branches. Keep user overrides and protected factory/account state separate from distributable defaults. Release/build workflows remain under development; do not claim a package or deployment passed a check that does not exist.
