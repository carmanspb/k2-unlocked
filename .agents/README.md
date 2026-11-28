# K2 Unlocked agent instructions

## Basic rules

- Work on a task branch and submit a PR. Never commit or push to `main`, merge PRs, enable auto-merge, or bypass protections. Only the human owner may update `main` or use administrator Always bypass, even when agents hold owner credentials.
- Follow [agent issue handling](issues.md). Fix the owning repository; transfer misfiled issues only between the owner's forks, preserving authorship, discussion and privacy. Keep third-party titles/descriptions unchanged, including headings; clarify in comments.
- Keep changes scoped; run appropriate checks and report results and gaps.
- Keep guidance durable: document responsibilities and procedures, not repository visibility, rollout status or task reports.
- Use past-tense PR titles and change summaries; follow the [PR format](../docs/development/pull-requests.md#pr-format). Omit owner-review/merge boilerplate from PRs and comments.
- Run `humanizer` on PR text and documentation; keep wording concise, specific, and factual.
- After opening or updating a PR, follow the [agent review workflow](pull-requests.md). Check base freshness, conflicts, reviews, bugs and CI; validate fixes, reply individually, and resolve addressed threads.
- Preserve printer identity, calibration, user data and recovery. Live changes require task-specific authorization; documentation work does not authorize deployment.
- Follow the [privacy policy](../docs/development/documentation-privacy.md) for repository content, reports and artifacts.
- Separate observed behavior, source inspection, and proposed behavior; record hardware/firmware scope and sources.

## Routing

| Task | Read first |
| --- | --- |
| Contributing | [Contribution guide](../CONTRIBUTING.md) |
| Component ownership and misplaced bugs | [Agent issue handling](issues.md), [repository layout](../docs/development/repository-layout.md) |
| Branches, commits, reviews, PRs | [Agent PR workflow](pull-requests.md), [shared PR policy](../docs/development/pull-requests.md) |
| GitHub protection setup | [Repository protection](../docs/development/repository-protection.md) |
| Verifying protection after settings changes | [Protection verification](../docs/development/repository-protection.md#verification) |
| OTA package preparation | [Preparation guide](../docs/development/ota-package-preparation.md), [path policy](../packaging/protected-paths.json) |
| Documentation work | [Audience and placement](documentation.md), [documentation index](../docs/README.md) |
| Stock updates, recovery, identity, account, camera | [Stock Creality firmware index](../docs/stock-creality/README.md), then its relevant topic |

Keep the root AGENTS.md as a short router. Store agent-specific instructions in .agents/ and shared contributor policies in docs/development/. Keep guidance focused on responsibilities and procedures.
