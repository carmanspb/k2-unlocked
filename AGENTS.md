# K2 Unlocked agent instructions

## Basic rules

- Work on a task branch and submit a PR. Never commit or push to `main`, merge PRs, enable auto-merge, or bypass protections. Only the human owner may update `main` or use administrator Always bypass, even when agents hold owner credentials.
- Keep changes scoped; validate them with checks appropriate to the change. Report what was verified and what remains unknown.
- Use past-tense PR titles and change summaries; follow the [PR format](docs/development/pull-requests.md#pr-format). Omit owner-review/merge boilerplate from PRs and comments.
- Run `humanizer` on PR text and documentation; keep wording concise, specific, and factual.
- After opening or updating a PR, follow the [review loop](docs/development/pull-requests.md#review-follow-up-loop). Address agent reviews and reported bugs; validate fixes, reply individually, and resolve addressed threads.
- Preserve printer identity, calibration, user data, and a recovery path. Live printer changes require task-specific user authorization; documentation work does not authorize deployment or flashing.
- Follow the [documentation privacy policy](docs/development/documentation-privacy.md). Keep personal data, PC-specific paths, account-bound credentials/identifiers, device identities, backups, and raw private logs outside repository content, PRs, and artifacts.
- Separate observed behavior, source inspection, and proposed behavior; record hardware/firmware scope and sources.

## Routing

| Task | Read first |
| --- | --- |
| Branches, commits, reviews, PRs | [PR policy](docs/development/pull-requests.md) |
| GitHub protection setup | [Repository protection](docs/development/repository-protection.md) |
| Preparing public visibility or changing GitHub plan | [Publication gate](docs/development/repository-protection.md#publication-gate) |
| Documentation work | [Documentation index](docs/README.md) |
| Documentation, examples, logs, screenshots, artifacts | [Privacy and portability](docs/development/documentation-privacy.md) |
| Stock updates, recovery, identity, account, camera | [Stock Creality firmware index](docs/stock-creality/README.md), then its relevant topic |

Add routes when implementation, validation, and release-preparation guides exist. Keep detailed procedures in those guides rather than expanding this file.
