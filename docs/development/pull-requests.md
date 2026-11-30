# Pull request policy

Normal changes to `main` go through a pull request. This applies to documentation, configuration, workflows, agent instructions, and code. The owner retains administrator Always bypass for emergency direct changes.

## Contribution workflow

1. Read the contribution guide and relevant topic documentation. Use a [task branch](#branch-and-pr-naming).
2. Make a scoped change. Update documentation and run checks appropriate to its impact. For documentation, check links, factual claims, whitespace, and the [privacy and portability policy](documentation-privacy.md), including staged files, examples, screenshots, and artifacts; firmware/hardware validation requirements will be documented separately.
3. Open a PR against `main` using the format below. For stacked changes, target the dependency branch and identify the dependency under Risks & Deployment Notes. Request review through GitHub's review controls when applicable.
4. Complete the review follow-up loop below, including automated reviews and bugs reported against the change.
5. Only the owner merges after reviewing the final diff and validation.

Changes to contribution policy and repository protections also require owner review.

## Branch and PR naming

Choose the category that describes the main outcome. Use a lowercase, hyphenated branch description and a short, past-tense PR title after the prefix. Aim for 72 characters or fewer in the title. Use the category of the work for related documentation and tests.

| Category | Use for | Branch example | PR title example |
| --- | --- | --- | --- |
| Repository | Repository setup, agent guidance, contributor workflows, templates, and CI administration | `repo/align-agent-guidance` | `Repository: Added shared agent guidance` |
| Fix | Bugs and regressions | `fix/camera-reconnect` | `Fix: Restored camera preview after reconnect` |
| Feature | New or improved user-facing behavior | `feat/cfs-slot-preview` | `Feature: Added a preview of the selected CFS slot` |
| Maintenance | Dependency updates and internal changes that preserve behavior | `maint/update-camera-dependency` | `Maintenance: Updated the camera transport dependency` |

If a fix has a GitHub issue, put its reference in the title and branch name:

- Same repository: `Fix #42: Restored camera preview` and `fix/42-camera-reconnect`.
- Another repository: `Fix k2-unlocked#42: Restored camera preview` and `fix/k2-unlocked-42-camera-reconnect`. Use the repository's GitHub name. Qualify the title reference with the owner if the issue is under a different owner.

Use a plain issue link in the PR body if an issue exists. Use the basic fix format for work without an issue. Keep release versions out of task branch names and PR titles. Apply the naming rules to new branches without renaming branches used by existing PRs.

If the target repository enforces a different title or branch syntax, follow its checks. Keep the full issue link in the PR body.

## PR format

Write the title and change summary so they can be reused in release notes.

**Description:** use these sections, with short paragraphs or parallel bullets:

| Section | Include |
| --- | --- |
| Summary | Brief Problem and Solution bullets. Explain why the change was needed and the completed approach. Include Related Issue only for a real issue; use a plain issue reference so the maintainer can close the issue. |
| Key Changes | Main technical or documentation changes, in past tense. Describe component behavior and rationale, not a line-by-line diff. |
| Testing & Verification | Applicable completed checks and results; unit, integration/E2E, and manual checks as relevant. Include reproducible manual steps for behavior changes and relevant hardware/firmware scope. A code review does not replace hardware validation. |
| Screenshots / Screen Recordings | For UI/UX changes, include sanitized before/after images or recordings reviewers can access. If evidence is unavailable, omit this section and identify any material visual check still needed under Testing & Verification. |
| Risks & Deployment Notes | Material gaps, compatibility/breaking changes, migrations, new environment variables, deployment/rollback requirements, or PR dependencies. Omit when none apply. |

Use the [PR template](../../.github/pull_request_template.md) as the baseline and remove inapplicable sections, testing rows, and placeholder prompts. Never invent issues, tests, or screenshots to fill the template. Mark a testing checkbox complete only when the check actually passed; disclose relevant checks that were not run. Documentation-only changes can report link, consistency, and privacy checks without unit/E2E rows or UI steps.

Keep the description proportional to the change. Do not copy the investigation transcript, raw tool output, an internal workflow checklist, or unrelated implementation details. Follow the documentation privacy policy.

Keep prose concise, specific and factual. Cut filler, vague claims and repeated points while preserving the required format and technical evidence.

## Review follow-up loop

Review feedback from people and automated reviewers, including bug reports in inline threads, PR comments and linked issues. Evaluate findings against the code and evidence; fix valid problems, validate and push the changes.

Reply to each specific comment in its existing thread with the fix and validation evidence. Resolve addressed threads only after the fix is pushed, validated and explained. Keep disputed or unverified findings open with the reason. Refresh feedback and check results before requesting another review; report pending checks and material gaps. Only the owner merges.

## GitHub enforcement

`CODEOWNERS` identifies the review owner for all files. It does not prevent direct pushes or independently enforce approval. Auto-merge is disabled in the repository.

See [repository protection](repository-protection.md) for the Main Protection configuration and verification procedure. Configured Active status and effective enforcement are separate; do not claim enforcement has been tested until it has been verified on a supported plan/visibility combination.
