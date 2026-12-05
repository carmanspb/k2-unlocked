# Agent PR workflow

Follow the [contributor PR policy](../docs/development/pull-requests.md), including for documentation and agent guidance. Use the [branch and PR naming convention](../docs/development/pull-requests.md#branch-and-pr-naming) and follow the target repository's PR base, template, and required checks. The distribution targets `develop` for changes and `main` for promotion PRs from `develop`. Only the human owner merges or bypasses protection. Keep writes on the task branch. Agents must never approve for the owner or enable auto-merge.

## Before publishing

1. Fetch and integrate the latest target branch. Resolve conflicts on the task branch and preserve both changes. Use ordinary pushes.
2. Read the full diff against the PR base. Check scope, compatibility, debugging leftovers, generated files, sensitive data, and coverage of changed behavior.
3. Run the [required checks](testing.md) on the version being published.

## Write the PR

Use `humanizer` for PR text and review replies where available. Keep the technical facts. Omit boilerplate asking the owner to review or merge.

| Section | Include |
| --- | --- |
| Title | Use the category prefix and a past-tense outcome. Follow the target repository's title checks. |
| Summary | State the problem and what this PR delivers. If an issue exists, use a plain reference. For linked PRs, identify this PR's part. |
| Key Changes | Explain the behavior, interfaces, and decisions that matter to reviewers. |
| Testing & Verification | List checks and results. Name any material gap and the check needed to close it. |
| Screenshots / Screen Recordings | Embed sanitized before/after screenshots or link to recordings reviewers can open. Omit the section if there is no shareable evidence. Put any material visual check still needed under **Testing & Verification**. Keep private chat references and tool limitations out of the PR. |
| Risks & Deployment Notes | Include consequences of this change that affect compatibility, rollout, or rollback, or require maintainer action. Name what is affected and what to do. Include a verification gap here only if it must be resolved before release. Omit the section when empty. |

Keep unrelated findings and speculative risks out of the PR description.

## Follow up and hand off

1. After opening or pushing, allow two minutes for asynchronous reviewers. Read reviews, inline threads, PR comments, relevant linked bug reports, and check results. If the ChatGPT Codex connector is enabled and has neither started nor completed a review for the current head, post a PR comment containing only `@codex review`. Request it once per head, and check for an existing request before posting. Recheck pending reviewers and checks about every two minutes during the task. Report if no review arrived. Use the active task for follow-up.
2. Check the latest target and actual pushed head after opening, after each push, and before handoff. If the target advances, integrate it on the task branch, rerun affected checks, and push again.
3. Evaluate each finding against the code and evidence. Fix valid findings, verify, and push. Reply to the specific comment or issue with the fix and evidence. Start each reply with 🤖 on its own line. Resolve an inline thread after the validated fix and reply are posted. For mistaken findings, explain the evidence in the thread and resolve only when the concern is demonstrably addressed. Leave disputed or unverified threads open with the reason.
4. Repeat for each new head. At handoff, confirm the latest target is incorporated, the pushed head is the one checked, and GitHub reports `MERGEABLE`. Account for open findings and state any pending reviews, checks, or protection gates.

Inspect the PR with:

```sh
gh pr view <PR_NUMBER> --json headRefOid,baseRefName,mergeable,mergeStateStatus,statusCheckRollup
```

Recheck `UNKNOWN`. Resolve `CONFLICTING` or `DIRTY` on the task branch. Check reviews, CI, and protections to explain a `BLOCKED` state. Report unresolved states accurately.
