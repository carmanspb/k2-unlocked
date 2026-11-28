# Agent issue handling

Follow the [bug-reporting guide](../docs/development/bug-reports.md) and [repository map](../docs/development/repository-layout.md). Find the owning source repository before fixing a report.

The owner authorizes routine transfers of clearly misfiled issues between their K2 Unlocked repositories using their access. Do not transfer or create reports in upstream projects without explicit owner instruction, even when a bug reproduces upstream. Check permissions, visibility and reporter access; never broaden disclosure or bypass GitHub restrictions.

## Preserve the reporter's wording

For reports created by anyone other than the owner or an agent, never change the title or description, including headings. Transfer them as-is. Put triage notes, corrections, reproduction details and ownership explanations in comments; ask the reporter to update their report when needed. Transfer authorization does not authorize rewriting another person's issue.

## Transfer a misfiled issue

**Prefer GitHub's Transfer issue operation over closing and recreating it.** The original author and conversation stay attached; the old URL redirects. Moving the issue does not fix or close the bug.

Before transferring:

1. Confirm the responsible repository from evidence and read its contribution instructions. Verify the destination exists, accepts issues, and is not archived.
2. Confirm both repositories share an owner, the issue is open, and the acting account has the required access to both. Check visibility and reporter access; account ownership does not remove those constraints.
3. Inspect the report, discussion and attachments for private content. Routine transfers must not broaden disclosure or unexpectedly remove the reporter's access. GitHub blocks private-to-public transfers. A public replacement requires owner approval of sanitized content; do not copy private material to work around the restriction.
4. Transfer the existing issue, verify its destination/author/discussion, and update related references. Check labels, milestones and assignees; destination availability affects what is retained. Reply in the transferred issue with the ownership reason and destination, without claiming a fix.

If ownership is disputed, access is insufficient, visibility/access would change, or a canonical destination issue already exists, explain the situation in the existing report and link the appropriate tracker where disclosure permits. Do not silently close it. Use duplicate handling or an owner decision instead of deleting/recreating history.

The CLI supports `gh issue transfer <ISSUE_URL> <DESTINATION_OWNER/REPOSITORY>`. Discover the actual owner/destination at runtime. GitHub documents the [transfer constraints and retained metadata](https://docs.github.com/en/issues/tracking-your-work-with-issues/administering-issues/transferring-an-issue-to-another-repository).

## Fix in the owning repository

Read the destination's AGENTS.md and applicable .agents/ guidance before editing. Read its source before choosing the fix. Fix the owning component rather than a bundled/generated copy in the distribution. Link component and distribution follow-ups when necessary. Apply the [agent review workflow](pull-requests.md) to bug fixes and reported regressions.

Do not deploy or switch a printer to an upstream branch as a shortcut. Reply to the specific bug or review comment with the fix and evidence. Close reports only when the fix is delivered through the project's normal workflow, not because ownership changed. Only the human owner merges.
