# Bug reports and issue routing

Use the [repository ownership map](repository-layout.md) before creating or fixing a report. Search that repository's open and closed issues first. Keep one canonical report per root cause; link duplicates rather than copying the discussion into every project.

## Choose the owner

| Evidence | Route |
| --- | --- |
| Fluidd-only presentation or interaction failure | `k2-unlocked-fluidd` |
| Mainsail-only failure | `k2-unlocked-mainsail` |
| Native-screen interaction/rendering failure | `k2-unlocked-touchscreen` |
| Shared Moonraker API/service-control failure | `k2-unlocked-moonraker` |
| Motion, motor, CFS or core probing implementation failure | `k2-unlocked-klipper` |
| Shared profile, macro or configuration-fragment defect | `k2-unlocked-config` |
| Shared camera capture/stream/snapshot failure | `k2-unlocked-camera` |
| Creality account/app adapter failure | `k2-unlocked-creality-bridge` |
| Cartographer integration/calibration code defect | `k2-unlocked-cartographer` |
| Kernel, USB/driver, root filesystem or base-OS defect | `k2-unlocked-platform` |
| Release assembly, pins, compatibility, installer, OTA, coordinated migration or recovery defect | `k2-unlocked` |

A frontend displaying a backend error is not proof of a frontend bug. Compare the relevant API response or another client where practical. If ownership remains unclear or the tracker is inaccessible, use a distribution triage issue, state the uncertainty, and record the evidence. Route reports to the owner's K2 Unlocked forks, not the original upstream Klipper, Mainsail, Fluidd or other projects. Agents must not transfer or create upstream reports without the owner's explicit instruction, even when a bug reproduces upstream.

For a defect spanning components, select a canonical root-cause owner and link independently actionable component tasks. Use a distribution tracking issue only when release/integration work is needed; do not mirror every component bug here.

## Create a useful report

Use a specific title describing the failure and trigger, such as `Fluidd: camera view froze after reconnect`. PR titles describe completed work; a bug title must not imply an unfixed bug is already fixed.

Include the owning component, affected release/component versions, relevant non-unique printer model/board/options, reproduction steps, expected and actual behavior, frequency, and a small sanitized evidence sample. State whether results came from code inspection, simulator/automated checks or a live printer. Explain safety/print impact when relevant. Do not invent a reproduction or copy a full configuration/log to fill the form.

Apply the [privacy policy](documentation-privacy.md). Exclude account/device values, host addresses, local PC paths, secrets, pairing/QR codes and raw backups. Use safe placeholders and field names. Screenshots need the same review as text. Use existing labels where appropriate; missing labels do not justify guessing a diagnosis or duplicating the issue.

## Preserve the reporter's wording

Agents must not rename an issue or edit its description, including headings, unless the issue was created by the owner or an agent. Transfer third-party reports as-is. Put triage notes, corrections, reproduction details and ownership explanations in comments; ask the reporter to update their report when needed. Transfer authorization does not authorize rewriting another person's issue.

## Transfer a misfiled issue

Agents using the owner's access are authorized to transfer a clearly misfiled issue between the owner's repositories without asking for each routine transfer. **Prefer GitHub's Transfer issue operation over closing and recreating it.** The original author and conversation stay attached; the old URL redirects. Moving the issue does not fix or close the bug.

Before transferring:

1. Confirm the responsible repository from evidence and read its `AGENTS.md`/contribution instructions. Verify the destination exists, accepts issues, and is not archived.
2. Confirm both repositories share an owner, the issue is open, and the acting account has the required access to both. Check visibility and reporter access; account ownership does not remove those constraints.
3. Inspect the report, discussion and attachments for private content. Routine transfers must not broaden disclosure or unexpectedly remove the reporter's access. GitHub blocks private-to-public transfers. A public replacement requires owner approval of sanitized content; do not copy private material to work around the restriction.
4. Transfer the existing issue, verify its destination/author/discussion, and update related references. Check labels, milestones and assignees; destination availability affects what is retained. Reply in the transferred issue with the ownership reason and destination, without claiming a fix.

If ownership is disputed, access is insufficient, visibility/access would change, or a canonical destination issue already exists, explain the situation in the existing report and link the appropriate tracker where disclosure permits. Do not silently close it. Use duplicate handling or an owner decision instead of deleting/recreating history.

The CLI supports `gh issue transfer <ISSUE_URL> <DESTINATION_OWNER/REPOSITORY>`. Discover the actual owner/destination at runtime. GitHub documents the [transfer constraints and retained metadata](https://docs.github.com/en/issues/tracking-your-work-with-issues/administering-issues/transferring-an-issue-to-another-repository).

## Fix in the owning repository

Read the target project's instructions and inspect its actual source before editing. A bug reported here does not authorize a workaround in this repository's bundled/generated copy of a component. Fix the owning source on a task branch; validate it with that component's checks and open its PR. Link the original issue and any distribution pin/integration follow-up. Do not deploy or switch a printer to an upstream branch as a shortcut.

Reply to the specific bug/review comments with the fix and evidence. Follow the [delayed review loop](pull-requests.md#review-follow-up-loop). Resolve addressed review threads after validated fixes; close bug reports only when the fix is delivered through the project's normal issue/PR workflow, not merely because ownership was corrected. Only the human owner merges PRs.
