# Documentation audience and placement

All files under docs/ and the root CONTRIBUTING.md address users or human developers. Keep agent operating instructions in AGENTS.md or .agents/. Agent guides should link to shared documentation rather than duplicate its technical facts and contributor policies.

| Content | Location |
| --- | --- |
| Agent discovery and routing | Root AGENTS.md |
| Agent permissions, workflow, review polling, tool/skill use and reporting | .agents/ |
| Agent issue transfer, third-party wording protection and owner-credential restrictions | .agents/issues.md and .agents/pull-requests.md |
| Human contribution workflow, PR format, bug-report contents and project protection setup | CONTRIBUTING.md and docs/development/ |
| Product behavior, technical references, build/package commands and recovery procedures | Relevant topic under docs/ |

Before adding or editing documentation, identify who needs the instruction. A user reporting a bug needs the tracker and reporting requirements, not instructions for an agent moving someone else's issue. A developer preparing an OTA needs artifact contracts, protected data and validation commands, not agent approval or task-handoff rules.

Do not turn an agent instruction into apparent contributor policy by deleting the word "agent". Move it into .agents/ instead. Shared contributor requirements remain in human-facing documentation; agent instructions reference them. Keep docs/ independent of .agents/ so users do not have to follow agent workflows to contribute.

Keep guidance durable. Put task progress, rollout status and repository-visibility snapshots in issues or PRs, not reference documents. Preserve hardware scope, evidence and technical limitations where they are necessary for accurate development guidance.

Apply the [privacy policy](../docs/development/documentation-privacy.md), use humanizer, and check links after moving content. Technical safety and protected-storage requirements belong in the developer guides as well as the code that enforces them; do not remove them merely because they use words such as "must" or "preserve".
