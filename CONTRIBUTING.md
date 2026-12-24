# Contributing

Start with the [repository layout](docs/development/repository-layout.md). Contribute to the repository that owns the behavior; this repository assembles the distribution and its approved releases. Discuss substantial changes in an issue before implementation.

## Website and owner guides

Read the [owner guides](https://k2unlocked.org/guides/index.html) on the website. To make a correction or add a guide, edit the [Markdown source in `site/content/`](site/content/) and follow the [local preview instructions](site/README.md) to check your changes.

## Bugs, improvements, and discussions

Use the main K2 Unlocked repository for [bug reports, improvement requests, and discussions](docs/development/bug-reports.md), including topics that span multiple components.

## Changes and pull requests

- Read the target repository's contribution guide and build/test instructions before editing. Preserve upstream license and copyright notices.
- Work on a task branch. Keep the fix in its owning repository; link component and distribution PRs when a release pin or integration change is also needed.
- Follow the [PR format and review loop](docs/development/pull-requests.md): Conventional Commit titles, the agreed template, appropriate validation, review follow-up, and individual replies/resolution for addressed findings.
- Keep writing concise and specific. Follow the [privacy policy](docs/development/documentation-privacy.md) for reports, examples, logs, screenshots, and artifacts.
- Only the human owner merges. Component repositories can have stricter protection than this distribution repository; never assume the main project's emergency bypass applies elsewhere.

## Validation and releases

Use the owning component's actual checks; a touchscreen build command is not a distribution build command. Separate automated/simulator results from live printer testing. Plan live printer validation separately from software checks. Test new motion, heater, cutter and CFS behavior under supervision.

Components build and test their packages. The distribution selects exact versions, checksums, and compatible configurations, then validates the assembled release. Installed printers follow approved K2 Unlocked OTA releases, not upstream branches. Keep user overrides and protected factory/account state separate from distributable defaults. Report validation results in the PR or release record; claim only checks that actually passed.
