# Pull request policy

All changes to `main` go through a pull request. **Only the human owner, @carmanspb, performs final review and merge.** This applies to documentation, configuration, workflows, agent instructions, and code.

## Contributors and agents

1. Read `AGENTS.md` and the relevant topic guide. Use a task branch such as `docs/stock-creality-reference` or `fix/<description>`.
2. Make a scoped change. Update documentation and run checks appropriate to its impact. For documentation, check links, factual claims, whitespace, and private-data exclusion; firmware/hardware validation requirements will be documented separately.
3. Open a PR against `main` with the concrete change, validation results, and remaining limitations. Request the owner's review.
4. Complete the review follow-up loop below, including reviews from other agents and bugs reported against the change.
5. Leave the PR open for the owner. Agents must not merge, approve on the owner's behalf, enable auto-merge, push directly to `main`, force-push `main`, or bypass protection. Possession of owner credentials does not grant that authority.

The owner reviews the final diff and validation before merging. Do not treat a general instruction to implement or publish a branch as permission to merge. Changes to this policy and repository protections also require owner review.

## Review follow-up loop

Opening a PR or pushing a fix does not finish the task. Follow up on code reviews from other agents, automated reviewers, and humans, including bug reports in inline comments, review summaries, PR comments, or linked issues.

1. After opening a PR or pushing review fixes, allow **two minutes** for asynchronous reviewers to respond, then fetch the latest review submissions, inline threads, PR comments, relevant bug issues, and check results. Read their actual contents; a green check alone does not establish that review feedback is addressed.
2. If a reviewer or relevant check is still running, recheck at roughly **one-minute intervals** during the active task. Use short waits. If no review arrives, report that explicitly; do not claim an automated review passed. Do not create a recurring automation for this follow-up.
3. Evaluate each finding against the current code and evidence. Fix valid bugs and actionable comments on the PR branch. Add or run appropriate regression checks, update documentation where needed, and push the validated fix. Apply the same loop to bug-fix PRs and regressions reported after a fix.
4. **Reply to the specific comment that raised the finding**, in its existing review thread, with the fix/commit and validation evidence. For an issue or PR-level bug comment, reply there with a clear reference to that report. A general PR summary does not replace these replies.
5. **Resolve each addressed inline review thread after the fix is pushed and validated and the reply is posted.** Do not resolve first, silently dismiss a finding, or treat a stale/outdated marker as resolution. For a mistaken finding, explain the evidence in that same thread; resolve only when the concern is demonstrably addressed. Leave disputed, unverified, or blocked findings open and identify what is needed.
6. Repeat after each review-fix push, since it can trigger another agent review. Before handoff, refresh feedback/checks once more and account for every finding: fixed and replied/resolved, or explicitly still open with a reason. Report checks or reviews that remain pending. Leave merging to the owner.

## GitHub enforcement

`CODEOWNERS` assigns all files to @carmanspb. It does not prevent direct pushes or independently enforce approval. Auto-merge is disabled in the repository.

As checked on **2026-11-27**, GitHub rejected ruleset and branch-protection access with HTTP 403 because private-repository protection requires a supported paid plan. The repository remains private. **The policy is currently an agent/contributor instruction, not a server-enforced main-branch restriction.** Only @carmanspb currently has repository access; credentials used by agents still identify as that account.

See [repository protection](repository-protection.md) for the prepared rulesets, activation, and acceptance checks. Do not claim enforcement is active until GitHub returns the enabled rules and their behavior has been verified.
