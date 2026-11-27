# Pull request policy

All changes to `main` go through a pull request. **Only the human owner, @carmanspb, performs final review and merge.** This applies to documentation, configuration, workflows, agent instructions, and code.

## Contributors and agents

1. Read `AGENTS.md` and the relevant topic guide. Use a task branch such as `docs/stock-creality-reference` or `fix/<description>`.
2. Make a scoped change. Update documentation and run checks appropriate to its impact. For documentation, check links, factual claims, whitespace, and private-data exclusion; firmware/hardware validation requirements will be documented separately.
3. Open a PR against `main` with the concrete change, validation results, and remaining limitations. Request the owner's review.
4. Address review comments in the branch. Reply directly to the relevant inline comment when applicable; do not replace those replies with an unrelated top-level summary.
5. Leave the PR open for the owner. Agents must not merge, approve on the owner's behalf, enable auto-merge, push directly to `main`, force-push `main`, or bypass protection. Possession of owner credentials does not grant that authority.

The owner reviews the final diff and validation before merging. Do not treat a general instruction to implement or publish a branch as permission to merge. Changes to this policy and repository protections also require owner review.

## GitHub enforcement

`CODEOWNERS` assigns all files to @carmanspb. It does not prevent direct pushes or independently enforce approval. Auto-merge is disabled in the repository.

As checked on **2026-11-27**, GitHub rejected ruleset and branch-protection access with HTTP 403 because private-repository protection requires a supported paid plan. The repository remains private. **The policy is currently an agent/contributor instruction, not a server-enforced main-branch restriction.** Only @carmanspb currently has repository access; credentials used by agents still identify as that account.

See [repository protection](repository-protection.md) for the prepared rulesets, activation, and acceptance checks. Do not claim enforcement is active until GitHub returns the enabled rules and their behavior has been verified.
