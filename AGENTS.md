# K2 Unlocked agent instructions

These guidelines apply to the K2 Unlocked distribution and its components. The distribution assembles and releases the system. Use the [repository ownership map](docs/development/repository-layout.md) to identify where a change belongs. In a component checkout, also read that repository's `AGENTS.md` for local conventions and checks.

## Shared rules

Follow the [shared operating rules](.agents/README.md). The human owner merges changes. Live printer operations require task-specific authorization.

## Where to look

- **GitHub issues** · Follow the [agent issue workflow](.agents/issues.md) when the user provides a GitHub issue or asks you to work with the tracker. For direct requests in chat, start with the request and the repository. An issue search is optional unless the user asks for one.
- **Pull requests** · Follow the [PR workflow](.agents/pull-requests.md) when preparing or updating a PR. It routes you to the [branch, title, label, and description rules](.agents/pr-writing.md) when needed.
- **PR reviews** · Follow the [review and handoff workflow](.agents/pr-review.md) after opening or pushing a PR, or when addressing feedback.
- **Releases** · Follow the [release notes workflow](.agents/release-notes.md) when preparing a release draft.
- **Code quality** · Follow the [shared code quality guide](.agents/code-quality.md) when writing, changing, or reviewing code.
- **Testing** · Follow the [shared testing guidelines](.agents/testing.md) and use the component's test commands.
- **Logs, screenshots, and other evidence** · Follow the [privacy policy](docs/development/documentation-privacy.md).
- **Documentation** · Follow the [audience and placement rules](.agents/documentation.md) and use the [documentation index](docs/README.md) to find the relevant topic.
- **Repository protection** · Follow the [setup and verification guide](docs/development/repository-protection.md).
- **OTA packaging** · Follow the [preparation guide](docs/development/ota-package-preparation.md) and [protected path policy](packaging/protected-paths.json).
- **Stock firmware and recovery** · Start with the [stock firmware index](docs/stock-creality/README.md).
