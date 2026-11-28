# Pull request policy

Normal changes to `main` go through a pull request. This applies to documentation, configuration, workflows, agent instructions, and code. The owner retains administrator Always bypass for emergency direct changes.

## Contribution workflow

1. Read the contribution guide and relevant topic documentation. Use a task branch such as `docs/stock-creality-reference` or `fix/<description>`.
2. Make a scoped change. Update documentation and run checks appropriate to its impact. For documentation, check links, factual claims, whitespace, and the [privacy and portability policy](documentation-privacy.md), including staged files, examples, screenshots, and artifacts; firmware/hardware validation requirements will be documented separately.
3. Open a PR against `main` using the format below. For stacked changes, target the dependency branch and identify the dependency under Risks & Deployment Notes. Request review through GitHub's review controls when applicable.
4. Complete the review follow-up loop below, including automated reviews and bugs reported against the change.
5. Only the owner merges after reviewing the final diff and validation.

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

Keep prose concise, specific and factual. Cut filler, vague claims and repeated points while preserving the required format and technical evidence.

Do not append “Leave open for the owner's review and merge,” “Ready for owner review,” requests to merge, or equivalent boilerplate to PR descriptions, reviews, or comments. The owner-only merge rule belongs in policy and remains binding; it does not need to be repeated in each PR. Specific review-thread replies must still explain the fix and validation evidence for that finding.

## Review follow-up loop

Review feedback from people and automated reviewers, including bug reports in inline threads, PR comments and linked issues. Evaluate findings against the code and evidence; fix valid problems, validate and push the changes.

Reply to each specific comment in its existing thread with the fix and validation evidence. Resolve addressed threads only after the fix is pushed, validated and explained. Keep disputed or unverified findings open with the reason. Refresh feedback and check results before requesting another review; report pending checks and material gaps. Only the owner merges.

## GitHub enforcement

`CODEOWNERS` identifies the review owner for all files. It does not prevent direct pushes or independently enforce approval. Auto-merge is disabled in the repository.

See [repository protection](repository-protection.md) for the Main Protection configuration and verification procedure. Configured Active status and effective enforcement are separate; do not claim enforcement has been tested until it has been verified on a supported plan/visibility combination.
