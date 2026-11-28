# Repository protection

Normal changes follow the [PR policy](pull-requests.md). Only the human repository owner updates `main`. The owner retains administrator **Always bypass** for emergency direct changes, force pushes or deletion. Agents may never exercise that bypass, including with owner credentials.

## Protection configuration

[main-protection.json](../../.github/rulesets/main-protection.json) defines the Main Protection ruleset:

- Target the default branch with Active enforcement.
- Restrict updates and deletions, block force pushes, and require PRs.
- Reserve updates, including PR merges, for administrator bypass actors.
- Dismiss stale approvals and require resolved review threads.
- Allow merge, squash and rebase; require zero approvals, with code-owner and last-push approval requirements disabled.

Keep the owner as the sole administrator unless this policy is deliberately revised; granting administrator rights also grants bypass. Opening, editing or closing a PR does not itself need bypass. GitHub cannot distinguish the owner from an agent using the owner's credentials, so the agent prohibition remains binding regardless of enforcement.

Disable auto-merge. `CODEOWNERS` records ownership but is not an independent approval gate. GitHub disallows self-approval; the human owner reviews before merging. Add required CI checks when stable workflows exist.

## Apply configuration

Inspect repository settings and update the existing **Main Protection** ruleset rather than creating a duplicate. Run these commands from the repository root. Confirm exactly one matching ruleset before updating; discover repository identity and ruleset ID at runtime:

```sh
REPOSITORY=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
gh api "repos/${REPOSITORY}/rulesets" --jq '.[] | select(.name == "Main Protection") | {id, name, enforcement}'
RULESET_ID=$(gh api "repos/${REPOSITORY}/rulesets" --jq '.[] | select(.name == "Main Protection") | .id')
gh api --method PUT -H 'X-GitHub-Api-Version: 2026-03-10' \
  "repos/${REPOSITORY}/rulesets/${RULESET_ID}" \
  --input .github/rulesets/main-protection.json
gh api "repos/${REPOSITORY}/rulesets/${RULESET_ID}"
gh api "repos/${REPOSITORY}/rules/branches/main"
```

GitHub ruleset availability depends on the repository's plan and visibility. If GitHub rejects an update, report the limitation in the relevant issue or PR. A version-controlled payload does not establish that its values were applied.

## Verification

Verify protection after applying the configuration or changing the default branch, permissions, visibility or plan:

1. Compare saved settings with the version-controlled configuration. Confirm the default branch, Active enforcement, all four rules, administrator bypass scope and disabled auto-merge.
2. Confirm non-bypass users cannot directly update or merge into the protected branch, force-push it or delete it. Confirm the human owner's intended PR merge and emergency bypass access.
3. Use a temporary branch with equivalent protection for destructive checks; never delete or force-push `main` as a test.
4. Record results and any remaining gaps in the relevant issue or PR. Active configuration alone does not prove effective enforcement.

Sources: [GitHub ruleset availability and management](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository), [bypass configuration](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository), and [REST ruleset schema](https://docs.github.com/en/rest/repos/rules).
