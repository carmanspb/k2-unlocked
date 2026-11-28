# Agent PR workflow

Follow the shared [PR policy](../docs/development/pull-requests.md) for branches, titles, descriptions and validation. Never merge, approve on the owner's behalf, enable auto-merge, update `main` or bypass protection, even with owner credentials. Only the human owner may merge or use administrator bypass.

Run `humanizer` before publishing documentation, PR text or review replies. Keep the required format and technical facts; publish concise, specific final prose. If the skill is unavailable, apply its editing principles manually and do not claim it ran.

A request to implement a change or publish a branch is not permission to merge. Changes to agent guidance and protections follow the same PR workflow.

Do not append “Leave open for the owner's review and merge,” “Ready for owner review,” requests to merge, or equivalent boilerplate to PR descriptions, reviews, or comments. The owner-only merge rule belongs in policy and remains binding; it does not need to be repeated in each PR. Specific review-thread replies must still explain the fix and validation evidence for that finding.

## Base freshness and mergeability

Before opening a PR, fetch the current target branch and integrate it into the task branch. Resolve conflicts while preserving both changes' intended behavior, then rerun checks appropriate to the combined diff. Push only the task branch; never update the protected target or use force-push as a conflict workaround.

After opening a PR, after every push, and before the final response, fetch the latest target and check GitHub's mergeability for the actual PR head. A passing review does not establish that the PR can merge. If the target advanced, merge its latest remote ref into the task branch, resolve conflicts, validate and push; repeat the review and CI follow-up for the resulting head.

For this repository, inspect the PR with:

```sh
gh pr view <PR_NUMBER> --json headRefOid,baseRefName,mergeable,mergeStateStatus,statusCheckRollup
```

GitHub may report `UNKNOWN` while calculating mergeability. Recheck rather than claiming the branch is conflict-free. Resolve `CONFLICTING` / `DIRTY` states. Distinguish conflicts from pending CI, required reviews or other protection gates; a `BLOCKED` state alone is not evidence of a merge conflict. Do not bypass those gates.

Before handoff, confirm the checked head is the pushed head, the latest fetched target is incorporated, there are no unresolved conflicts, and GitHub reports `MERGEABLE`. Report any unknown, blocked or pending state accurately. This is a point-in-time check; repeat it if the target moves during the task.

## Review follow-up loop

Opening a PR or pushing a fix does not finish the task. Follow up on code reviews from other agents, automated reviewers, and humans, including bug reports in inline comments, review summaries, PR comments, or linked issues.

1. After opening a PR or pushing review fixes, allow **two minutes** for asynchronous reviewers to respond, then fetch the latest review submissions, inline threads, PR comments, relevant bug issues, check results, target-branch freshness and PR mergeability. Read their actual contents; a green check alone does not establish that review feedback is addressed.
2. If a reviewer or relevant check is still running, recheck at roughly **two-minute intervals** during the active task. Use short waits. If no review arrives, report that explicitly; do not claim an automated review passed. Do not create a recurring automation for this follow-up.
3. Evaluate each finding against the current code and evidence. Fix valid bugs and actionable comments on the PR branch. Add or run appropriate regression checks, update documentation where needed, and push the validated fix. Apply the same loop to bug-fix PRs and regressions reported after a fix.
4. **Reply to the specific comment that raised the finding**, in its existing review thread, with the fix/commit and validation evidence. For an issue or PR-level bug comment, reply there with a clear reference to that report. A general PR summary does not replace these replies.
5. **Resolve each addressed inline review thread after the fix is pushed and validated and the reply is posted.** Do not resolve first, silently dismiss a finding, or treat a stale/outdated marker as resolution. For a mistaken finding, explain the evidence in that same thread; resolve only when the concern is demonstrably addressed. Leave disputed, unverified, or blocked findings open and identify what is needed.
6. Repeat after each review-fix push, since it can trigger another agent review. Before handoff, refresh target freshness, mergeability, feedback and checks once more and account for every finding: fixed and replied/resolved, or explicitly still open with a reason. Report checks or reviews that remain pending. Leave merging to the owner.

