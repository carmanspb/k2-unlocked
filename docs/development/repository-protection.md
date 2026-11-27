# Repository protection

Target: private repository `carmanspb/k2-unlocked`, branch `main`. Policy: reviewed PRs; only the human @carmanspb merges. See the [PR policy](pull-requests.md).

## Current status

On **2026-11-27**, both ruleset and branch-protection APIs returned HTTP 403: “Upgrade to GitHub Pro or make this repository public to enable this feature.” Keep the repository private. Enabling protection requires a supported plan; no ruleset has been installed or behavior-tested. Auto-merge is disabled and only @carmanspb currently has repository access.

The JSON files below are reviewed configuration proposals, not evidence of active protection:

| Configuration | Intended enforcement |
| --- | --- |
| [main-pull-requests.json](../../.github/rulesets/main-pull-requests.json) | Require PRs and resolved review threads; prohibit deletion and force pushes; no bypass actors |
| [main-owner-updates.json](../../.github/rulesets/main-owner-updates.json) | Restrict updates to `main`; only user @carmanspb (ID `219259732`) can bypass this update restriction, and only through PRs |

The rulesets are separate so the owner's update permission cannot bypass the universal PR/deletion/force-push rules. Review count is zero: GitHub does not permit self-approval, and PRs created through the owner's agent credentials must remain mergeable by the sole owner. The owner's manual final review and exclusive merge access are the approval boundary. `CODEOWNERS` records ownership; it is not presented as a required-review gate.

GitHub cannot distinguish a human from automation using the same account. Agents must obey `AGENTS.md`; use separate, restricted automation credentials when available. Do not grant an app or bot bypass rights to `main`.

## Activation after plan support is available

The owner or explicitly authorized administrator should inspect existing rulesets first and update matching rules rather than creating duplicates. The payloads follow the [GitHub REST ruleset schema](https://docs.github.com/en/rest/repos/rules#create-a-repository-ruleset), including the `User` bypass actor. GitHub server validation is still pending.

From the repository root, create each missing ruleset:

```sh
gh api --method POST -H 'X-GitHub-Api-Version: 2026-03-10' \
  repos/carmanspb/k2-unlocked/rulesets \
  --input .github/rulesets/main-pull-requests.json
gh api --method POST -H 'X-GitHub-Api-Version: 2026-03-10' \
  repos/carmanspb/k2-unlocked/rulesets \
  --input .github/rulesets/main-owner-updates.json
gh api repos/carmanspb/k2-unlocked/rules/branches/main
```

Before reporting enforcement complete, verify both active rulesets and exact bypass scope, blocked direct updates, blocked non-owner merges, permitted owner PR merges, and blocked force pushes/deletion. Use a temporary test branch with equivalent protection for destructive checks; never test by deleting or force-pushing `main`. Add required CI checks when stable workflows exist rather than requiring nonexistent checks now.

Plan availability and PR-only bypass behavior are documented in [GitHub's ruleset guide](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository).
