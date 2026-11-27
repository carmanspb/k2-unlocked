# Pull request policy

Normal changes to `main` go through a pull request. This applies to documentation, configuration, workflows, agent instructions, and code. The human owner retains an administrator Always bypass for emergency direct changes; agents may never use that exception.

## Contributors and agents

1. Read `AGENTS.md` and the relevant topic guide. Use a task branch such as `docs/stock-creality-reference` or `fix/<description>`.
2. Make a scoped change. Update documentation and run checks appropriate to its impact. For documentation, check links, factual claims, whitespace, and the [privacy and portability policy](documentation-privacy.md), including staged files, examples, screenshots, and artifacts; firmware/hardware validation requirements will be documented separately.
3. Open a PR against `main` using the format below. For stacked changes, target the dependency branch and identify the dependency under Limitations. Request the owner's review through GitHub's review controls when applicable, rather than adding handoff boilerplate to the description.
4. Complete the review follow-up loop below, including reviews from other agents and bugs reported against the change.
5. Leave the PR open for the owner. Agents must not merge, approve on the owner's behalf, enable auto-merge, push directly to `main`, force-push `main`, or bypass protection. Possession of owner credentials does not grant that authority.

The owner reviews the final diff and validation before merging. Do not treat a general instruction to implement or publish a branch as permission to merge. Changes to this policy and repository protections also require owner review.

## PR format

Write the title and change summary so they can be reused in release notes. Describe the completed result, not an instruction or a work plan.

**Title:** use a short past-tense verb plus the concrete outcome; aim for 72 characters or fewer. Examples:

- `Fixed homing of missing axes before mesh calibration`
- `Added documentation privacy and PR writing policies`
- `Mapped protected identity storage and stock rollback files`

Avoid imperative titles such as `Map ...` or `Add ...`, generic titles such as `Documentation updates`, and conversational or administrative wording. Name the final scope, including when that scope changed during development.

**Description:** use these sections, with short paragraphs or parallel bullets:

| Section | Include |
| --- | --- |
| Summary | Brief Problem and Solution bullets. Explain why the change was needed and the completed approach. Include Related Issue only for a real issue; use `Closes #...` only when the PR actually resolves it. |
| Key Changes | Main technical or documentation changes, in past tense. Describe component behavior and rationale, not a line-by-line diff. |
| Testing & Verification | Applicable completed checks and results; unit, integration/E2E, and manual checks as relevant. Include reproducible manual steps for behavior changes and relevant hardware/firmware scope. A code review does not replace hardware validation. |
| Screenshots / Screen Recordings | Required for UI/UX changes: sanitized before/after images or recordings. Remove for other changes. If capture is blocked, state the missing evidence and reason. |
| Risks & Deployment Notes | Material gaps, compatibility/breaking changes, migrations, new environment variables, deployment/rollback requirements, or PR dependencies. Omit when none apply. |

Use the [PR template](../../.github/pull_request_template.md) as the baseline and remove inapplicable sections, testing rows, and placeholder prompts. Never invent issues, tests, or screenshots to fill the template. Mark a testing checkbox complete only when the check actually passed; disclose relevant checks that were not run. Documentation-only changes can report link, consistency, and privacy checks without unit/E2E rows or UI steps.

Keep the description proportional to the change. Do not copy the investigation transcript, raw tool output, an internal workflow checklist, or unrelated implementation details. Follow the documentation privacy policy.

Run the `humanizer` skill before publishing PR titles, descriptions, review replies, or documentation. Keep the required template structure and technical facts. Cut filler, vague claims, repeated points, and promotional language; name the actual change and evidence. If the skill is unavailable, apply these checks manually and do not claim it ran. Publish the final text, not the editing transcript.

Do not append “Leave open for the owner's review and merge,” “Ready for owner review,” requests to merge, or equivalent boilerplate to PR descriptions, reviews, or comments. The owner-only merge rule belongs in policy and remains binding; it does not need to be repeated in each PR. Specific review-thread replies must still explain the fix and validation evidence for that finding.

## Review follow-up loop

Opening a PR or pushing a fix does not finish the task. Follow up on code reviews from other agents, automated reviewers, and humans, including bug reports in inline comments, review summaries, PR comments, or linked issues.

1. After opening a PR or pushing review fixes, allow **two minutes** for asynchronous reviewers to respond, then fetch the latest review submissions, inline threads, PR comments, relevant bug issues, and check results. Read their actual contents; a green check alone does not establish that review feedback is addressed.
2. If a reviewer or relevant check is still running, recheck at roughly **two-minute intervals** during the active task. Use short waits. If no review arrives, report that explicitly; do not claim an automated review passed. Do not create a recurring automation for this follow-up.
3. Evaluate each finding against the current code and evidence. Fix valid bugs and actionable comments on the PR branch. Add or run appropriate regression checks, update documentation where needed, and push the validated fix. Apply the same loop to bug-fix PRs and regressions reported after a fix.
4. **Reply to the specific comment that raised the finding**, in its existing review thread, with the fix/commit and validation evidence. For an issue or PR-level bug comment, reply there with a clear reference to that report. A general PR summary does not replace these replies.
5. **Resolve each addressed inline review thread after the fix is pushed and validated and the reply is posted.** Do not resolve first, silently dismiss a finding, or treat a stale/outdated marker as resolution. For a mistaken finding, explain the evidence in that same thread; resolve only when the concern is demonstrably addressed. Leave disputed, unverified, or blocked findings open and identify what is needed.
6. Repeat after each review-fix push, since it can trigger another agent review. Before handoff, refresh feedback/checks once more and account for every finding: fixed and replied/resolved, or explicitly still open with a reason. Report checks or reviews that remain pending. Leave merging to the owner.

## GitHub enforcement

`CODEOWNERS` identifies the review owner for all files. It does not prevent direct pushes or independently enforce approval. Auto-merge is disabled in the repository.

See [repository protection](repository-protection.md) for the saved Main Protection ruleset, pending improvements, and publication gate. Configured Active status and effective enforcement are separate; do not claim enforcement has been tested until it has been verified on a supported plan/visibility combination.
