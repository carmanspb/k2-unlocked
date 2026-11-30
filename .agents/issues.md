# Working on K2 Unlocked issues

Use this workflow when the user provides a GitHub issue or asks you to work with the tracker. For direct requests in chat, start from the request and the relevant code. Do not require an issue or a tracker search before starting.

Use the main `k2-unlocked` tracker for K2 Unlocked bugs and improvements. Keep existing issues in place and preserve their titles and descriptions. For a K2 report filed in a component tracker, link an existing central issue or direct the reporter to the main tracker. Get explicit owner authorization before filing upstream.

## Investigate and implement

1. When triaging a report, check for duplicates and related PRs where useful. For bugs, identify the affected release, hardware, and components, then establish expected behavior and reproduce the failure where possible. For improvements, establish the user's goal and expected outcome. Mark open questions.
2. Use the [ownership map](../docs/development/repository-layout.md) and read the affected repositories' guidance. For cross-component work, identify changes per repository, compatible versions, behavior during a partial rollout, and any required merge or release order.
3. Use a task branch per changed repository. If the work has a central issue, link it from each PR with a plain reference. Include a distribution PR when pins, packaging, or integration change. Use the [PR workflow](pull-requests.md) and [testing guidelines](testing.md).

## Reply on the issue

Group questions into one comment. Comment when you need information or a decision, or when a finding changes the scope or outcome. Keep routine progress, CI updates, and review replies in the relevant PRs.

After verification, post one fix summary. Link every contributing PR and explain what each changed. Say which PRs are open or merged and name the release containing the fix when available. Describe any material verification gap. Leave closure to the human maintainer and use plain references in PRs and commits to prevent automatic closure.
