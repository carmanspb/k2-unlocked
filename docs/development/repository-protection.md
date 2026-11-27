# Repository protection

Normal changes follow the [PR policy](pull-requests.md). Only the human repository owner updates `main`; the owner explicitly retains an administrator **Always bypass** for emergency direct changes, force pushes, or deletion. Agents may never exercise that bypass.

## Saved GitHub configuration

On **2026-11-27**, the owner created the **Main Protection** ruleset. Locate it under the repository's **Settings → Rules → Rulesets**. GraphQL readback confirmed:

| Setting | Saved value |
| --- | --- |
| State / target | Active / branch |
| Branch selector | `~DEFAULT_BRANCH`, currently `main` |
| Bypass | Repository administrator role (ID `5`), Always |
| Rules | Restrict updates, restrict deletions, block force pushes, require PRs |
| Allowed merge methods | Merge, squash, rebase |
| Required approvals | `0`; code-owner and last-push approval requirements off |
| Dismiss stale approvals | Off; desired improvement: **On** |
| Require resolved review threads | Off; desired improvement: **On** |

Restrict updates reserves updates, including PR merges, for bypass actors. The repository owner was the only account with access at the time of verification. Keep the owner as the sole administrator unless this policy is deliberately revised: granting another account administrator rights also grants this bypass. Opening, editing, or closing a PR does not itself need a bypass.

GitHub cannot distinguish the owner from an agent using the owner's credentials. The agent prohibition remains necessary even when GitHub enforcement is available. Auto-merge is disabled. `CODEOWNERS` records ownership but is not an independent approval gate. Approval count remains zero because GitHub disallows self-approval and agent-authored PRs currently use the owner's account; the owner reviews before normal merges.

## Private now, public later

The ruleset is **saved as Active**, but enforcement is unavailable for this private repository on the current plan. GitHub Free supports branch rulesets for public repositories; GitHub Pro also supports private ones. Publishing or upgrading makes an Active ruleset eligible for enforcement; a Disabled ruleset would remain disabled. Effective enforcement still needs verification.

REST ruleset access returned HTTP 403. GraphQL could read the saved ruleset, but both create and update mutations were rejected with the same plan restriction. **No requested server-side improvements were saved.** Do not mistake that limitation for absence of the owner's saved ruleset, or create a duplicate later.

## Version-controlled desired configuration

[main-protection.json](../../.github/rulesets/main-protection.json) is the desired import/update payload. It preserves the owner's administrator Always bypass and existing four rules, and enables stale-approval dismissal and review-thread resolution. Those two changes are pending server-side application and validation. Add required CI checks when stable workflows exist; do not require nonexistent checks now.

Once GitHub permits updates, inspect existing settings and update the existing **Main Protection** ruleset rather than POSTing another one. Run these commands from the repository root. Confirm exactly one matching ruleset before the update; repository identity and ruleset ID are discovered at runtime:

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

## Publication gate

Before changing visibility or upgrading the plan, the owner must review the saved ruleset against the desired configuration and identify pending changes. Keep the repository private until the owner explicitly chooses publication. After the plan/visibility change:

1. Confirm the intended default branch, Active status, all four rules, administrator bypass scope, and auto-merge disabled.
2. Apply the pending improvements to the existing ruleset and save a fresh readback. Resolve any validation differences; do not report planned values as saved values.
3. Confirm non-bypass users cannot directly update or merge into the protected branch, force-push it, or delete it. Confirm the human owner's intended PR merge and emergency bypass access. Use a temporary branch with equivalent protection for destructive tests; never delete or force-push `main` as a test.
4. Record the effective enforcement result and remaining gaps here. Configured Active status alone is not evidence that these behavior checks passed.

Sources: [GitHub ruleset availability and management](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository), [bypass configuration](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository), and [REST ruleset schema](https://docs.github.com/en/rest/repos/rules).
