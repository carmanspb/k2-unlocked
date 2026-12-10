# Agent PR workflow

Use for all changes, including documentation, configuration, workflows, and
agent guidance. Follow the target repository's base, checks, and local rules.
Only the human owner merges or bypasses protection; never approve for the owner
or enable auto-merge.

1. **Start:** follow the [shared operating rules](README.md) and
   [branch naming](pr-writing.md#branch-naming). Use a task branch. For the
   distribution, target `develop` for changes; promote `develop` to `main`
   through a separate owner-reviewed PR. For stacked changes, target the
   dependency branch and identify it under Risks & Deployment Notes.
2. **Sync:** fetch and integrate the latest PR base. Resolve conflicts on the
   task branch, preserving both changes. Use ordinary pushes.
3. **Inspect:** read the full diff against the base. Check scope, compatibility,
   debugging leftovers, generated files, sensitive data, and coverage.
4. **Validate:** run the [required checks](testing.md) on the version being
   published. For docs, check links, factual claims, whitespace, and
   [privacy](../docs/development/documentation-privacy.md).
5. **Write and publish:** follow [PR writing](pr-writing.md), use the target
   repository's template and conventional title checks. Validate every
   `Requires:` line using the [dependency declaration checklist](pr-writing.md#validate-every-dependency-before-publishing-a-pr)
   before creating or updating the PR.
6. **Follow up:** complete the [review and handoff workflow](pr-review.md)
   after opening or pushing. Request review through GitHub controls when
   applicable. Changes to contribution policy or protections require owner
   review.

For repository protection questions, use the
[setup and verification guide](../docs/development/repository-protection.md).
`CODEOWNERS` identifies reviewers; it does not itself enforce approval.
Auto-merge is disabled in the distribution. Do not claim effective enforcement
without verification on a supported plan and visibility.
