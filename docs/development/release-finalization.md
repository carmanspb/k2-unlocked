# Coordinated release finalization

The legacy manual `release.yml` draft publisher has been retired. The distribution finalizer publishes the prepared bytes selected by the coordinated
release request. Component and Platform preparation do not publish releases.

## Approval and publication

A successful `assemble-candidate.yml` run starts finalization automatically.
Alpha and beta releases remain drafts in every participating repository. A stable
assembly opens or reuses the same-repository `develop` → `main` promotion PR.
The owner reviews and merges that PR. The successful assembly and approved
promotion then start publication automatically, in this order:

1. Selected components and Services.
2. Platform, when the request selects Platform publication.
3. Full distribution firmware, when requested.
4. The new signed Feed, when requested.

Unchanged component and Platform preparations retain their previous releases.
A reused signed Feed is not published again. Component-only requests do not
allocate or publish a distribution version. Existing releases and older major
version feeds remain available. This workflow does not deploy Pages.

The `release/candidate-ready` status verifies an existing successful assembly
against the exact candidate bytes before stable promotion. It permits only
root Markdown, `docs/`, and `.agents/` changes after assembly. Runtime Markdown,
packaging, assets, and unknown code changes require a new assembly. Promotions
without an active coordinated request can still proceed through normal checks.

## Credentials and deployment

Configure the `release-orchestration` environment in the distribution and shared
Feed repositories after the workflows reach protected `main`. Allow only `main`
for this environment, with no required reviewers so routine finalization can run
automatically. Store `K2_RELEASE_APP_PRIVATE_KEY` as an environment secret and
`K2_RELEASE_APP_ID` as a repository variable.

The App installation needs Actions read, Contents write, and Pull requests read
in participating repositories. Root promotion additionally needs Actions write
and Pull requests write. Feed dependency approval also needs Environments read.
Pull requests write also covers the promotion PR label. Each job mints tokens
only for the repositories and permissions its phase needs. A key stored as a repository-wide
secret would also be available to feature-branch dispatch workflows; use the
environment secret.

Add `release/candidate-ready` to the main protection template only after the
readiness workflow and finalizer are present on protected `main`. Preserve
owner-only merges, merge commits, and the same-repository `develop` promotion
check. Do not require an up-to-date branch: an approved promotion must preserve
the complete `develop` tree without reverse history merges.

## Checkpoints and recovery

Before creating a release or tag, finalization uploads the exact combined notes
and selected assembly handles as `release-finalization-plan`, then creates an
internal `repo/release-finalization-<request-id>/...` reference. The reference
encodes the assembly run, artifact, approved promotion, and plan artifact IDs.
The saved plan also retains the exact successful assembly attempt.
It points to an existing assembly commit and creates no source commits.

A retry uses these exact handles and notes, even if another assembly succeeds or
`main` advances or the assembly is rerun. New artifact discovery matches the
successful emitting job of the exact run attempt, including inherited successful
jobs on failed-job reruns. Saved IDs are downloaded directly without name-based
selection or asset overwrites. The approved promotion must remain an ancestor of protected
`main`. Existing tags, release bodies, and assets must match exactly; a retry can
complete missing draft uploads but cannot retag or overwrite different bytes.
A checksum mismatch, expired artifact, or missing checkpoint stops publication.
Plan artifacts are retained for 90 days; recover failed requests before their
prepared artifacts expire.

After every selected phase succeeds, finalization records a completion reference
and removes only `repo/release-request-<request-id>` whose commit still equals
the original coordinator workflow commit. Cleanup uses an atomic Git lease
precondition, so a concurrently reassigned request reference is preserved. A partial failure retains the lease
and checkpoint. To resume an interrupted request, rerun the failed finalizer or
dispatch `finalize-release.yml` on `main` with its existing `request-id`.

Combined notes compare the exact included component and Platform sources with
the prior published full firmware. They include applicable component changes
that were already released independently and use the approved categorized notes
renderer. Firmware ZIPs, APK bundles, signatures, and prepared component assets
are published without rebuilding them.
