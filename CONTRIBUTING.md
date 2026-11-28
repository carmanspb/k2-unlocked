# Contributing

Start with the [repository layout](docs/development/repository-layout.md). Contribute to the repository that owns the behavior; this repository assembles the distribution and its approved releases. Discuss substantial changes in an issue before implementation.

## Bugs and issue ownership

Search the owning repository for existing reports, then follow the [bug-reporting guide](docs/development/bug-reports.md). Report a Fluidd bug in `k2-unlocked-fluidd`, for example, rather than treating the distribution repository as a shared inbox. If the owner is unclear, open a triage report here with the evidence gathered so far.

## Changes and pull requests

- Read the target repository's contribution guide and build/test instructions before editing. Preserve upstream license and copyright notices.
- Work on a task branch. Keep the fix in its owning repository; link component and distribution PRs when a release pin or integration change is also needed.
- Follow the [PR format and review loop](docs/development/pull-requests.md): past-tense titles, the agreed template, appropriate validation, review follow-up, and individual replies/resolution for addressed findings.
- Keep writing concise and specific. Follow the [privacy policy](docs/development/documentation-privacy.md) for reports, examples, logs, screenshots, and artifacts.
- Only the human owner merges. Component repositories can have stricter protection than this distribution repository; never assume the main project's emergency bypass applies elsewhere.

## Validation and releases

Use the owning component's actual checks; a touchscreen build command is not a distribution build command. Separate automated/simulator results from live printer testing. Plan live printer validation separately from software checks. Test new motion, heater, cutter and CFS behavior under supervision.

Components build and test their packages. The distribution selects exact versions, checksums, and compatible configurations, then validates the assembled release. Installed printers follow approved K2 Unlocked OTA releases, not upstream branches. Keep user overrides and protected factory/account state separate from distributable defaults. Report validation results in the PR or release record; claim only checks that actually passed.
