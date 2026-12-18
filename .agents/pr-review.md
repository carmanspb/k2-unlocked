# PR review and handoff

Follow the [shared GitHub comment rules](README.md#github-comments).
Use `humanizer` for review replies where available. Only the human owner
merges or bypasses protection. Never approve for the owner or enable auto-merge.

## Review loop

1. **Collect feedback:** after opening or pushing, allow two minutes for
   asynchronous reviewers. Read reviews, inline threads, PR comments, linked
   bug reports, and check results.
   - If the ChatGPT Codex connector is enabled and has neither started nor
     completed review of the current head, post exactly `@codex review`.
     Check for an existing request; request once per head.
   - Recheck pending reviews and checks about every two minutes in the active
     task. Report if no review arrived.
2. **Stay current:** check the latest target and actual pushed head after
   opening, after each push, and before handoff. If the base advances,
   integrate it on the task branch, rerun affected checks, and push again.
3. **Address findings:** evaluate each against code and evidence.
   - Fix valid findings, validate, and push. Reply to the specific comment
     or issue with the fix and evidence. Start the reply with 🤖 on its own
     line. Resolve inline threads only after the fix and reply are posted.
   - For mistaken findings, explain the evidence in the thread; resolve
     only when demonstrably addressed. Leave disputed or unverified threads
     open with the reason.
4. **Repeat and hand off:** repeat for each new head. Confirm the latest
   base is incorporated, the checked head is pushed, and GitHub reports
   `MERGEABLE`. Verify the conventional title against [PR writing](pr-writing.md).
   Account for open findings, pending reviews, checks, and protection gates.

Inspect the PR with:

```sh
gh pr view <PR_NUMBER> --json headRefOid,baseRefName,mergeable,mergeStateStatus,statusCheckRollup
```

Recheck `UNKNOWN`. Resolve `CONFLICTING` or `DIRTY` on the task branch. Check reviews, CI, and protections to explain a `BLOCKED` state. Report unresolved states accurately.

## Release the primary checkout at handoff

Once review and check follow-up for the active task is complete, verify that
the task branch is clean and its local HEAD matches the fetched remote branch
and the PR head. If the primary checkout is on that task branch, return it to
the repository's default branch and fast-forward from the remote when safe.
Keep the task branch available for review fixes while the PR is open. If
local work, another active task, or a diverged default branch blocks the switch,
preserve the checkout and report the blocker.

## After merge

A later agent can finish cleanup if the original agent has handed off. Verify
on GitHub that the PR merged and fetch with pruning after GitHub removes the
remote task branch. Return an idle, clean primary checkout to its default
branch and fast-forward it from the remote when safe.

Before removing a task worktree or local branch, check for staged, unstaged,
and untracked changes and confirm that the local branch tip is reachable
from the merged PR's recorded head or the updated base. Checking the PR head
also covers squash merges, where the original commits may be absent from the
base history. If you cannot verify that the work is preserved, leave it in
place and report what blocked cleanup.
