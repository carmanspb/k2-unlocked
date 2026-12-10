# Repository protection

This guide covers the rulesets that enforce the repository's [PR policy](pull-requests.md). Changes enter `develop` through pull requests. The repository owner promotes `develop` to `main` through a merge-commit PR.

## Protection configuration

| Ruleset | What it enforces |
| --- | --- |
| [Develop Protection](../../.github/rulesets/develop-protection.json) | Requires PRs and resolved review threads. Blocks force pushes and deletion. |
| [Main Update Access](../../.github/rulesets/main-update-access.json) | Reserves updates to `main`, including PR merges, for repository administrators. |
| [Main Protection](../../.github/rulesets/main-protection.json) | Requires a merge-commit PR with resolved review threads and passing **Develop promotion** and **release/candidate-ready** checks. Blocks force pushes and deletion. |

Keep the owner as the sole repository administrator. The administrator bypass applies only to **Main Update Access**. **Main Protection** applies to all actors, including the owner. Keep auto-merge disabled. The synthetic promotion merge must have exactly the current main and develop parents and the complete develop tree. Keep strict up-to-date checks disabled so promotion does not require reverse history merges.

## Apply the rulesets

1. Promote the promotion, candidate readiness, and finalization workflows to protected `main` before updating the ruleset. Verify that GitHub Actions reports **Develop promotion** on the test merge commit and **release/candidate-ready** on the develop head. Confirm that a same-repository `develop` PR passes and a PR from another branch fails.
2. In **Settings → Rules → Rulesets**, create **Main Update Access** from its JSON file. If the ruleset already exists, update it in place. Make sure it is active before the next step so the owner-only update restriction remains in force.
3. Update the existing **Main Protection** ruleset with its JSON file.
4. Compare the live **Develop Protection** ruleset with its JSON file and reconcile any differences.

To update an existing ruleset with GitHub CLI, run the following from the repository root after confirming there is exactly one ruleset with the specified name. Set `RULESET_NAME` and `RULESET_FILE` to the ruleset you are updating and its JSON file.

```sh
REPOSITORY=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
RULESET_NAME='Main Protection'
RULESET_FILE=.github/rulesets/main-protection.json
RULESET_ID=$(gh api "repos/${REPOSITORY}/rulesets" --paginate |
  jq -er --arg name "$RULESET_NAME" -s '[.[][] | select(.name == $name) | .id] | select(length == 1) | .[0]')
gh api --method PUT "repos/${REPOSITORY}/rulesets/${RULESET_ID}" \
  --input "${RULESET_FILE}"
```

## Verify enforcement

1. Confirm all three rulesets are active, `main` is the default branch, and auto-merge is disabled.
2. Confirm the owner can merge a passing `develop` promotion and that GitHub blocks a promotion from another branch, even for the owner.
3. Confirm a non-admin cannot merge into `main`, and both branches reject direct pushes, force pushes, and deletion. Use temporary branches with equivalent protection for destructive tests.
4. Record the observed results and any remaining gaps in the relevant PR.

The [coordinated finalizer](../release-orchestration/release-finalization.md) automatically opens stable promotion PRs after assembly. The readiness status verifies the exact existing assembly; promotions without an active request remain possible. Apply templates only after these workflows are available on the protected head.

See [GitHub's ruleset documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) and the [REST ruleset schema](https://docs.github.com/en/rest/repos/rules).
