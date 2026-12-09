# Coordinated release finalization

For the operator workflow, see [Run the release pipeline](release-orchestration.md).
The legacy manual `release.yml` draft publisher has been retired. The distribution finalizer publishes the prepared bytes selected by the coordinated
release request. Component preparation creates durable draft releases for review.
Platform publication creates its release during finalization.

## Approval and publication

A successful `assemble-candidate.yml` run starts finalization automatically.
Alpha and beta releases remain drafts in every participating repository. A stable
assembly opens or reuses the same-repository `develop` → `main` promotion PR.
The owner reviews and merges that PR. The successful assembly and approved
promotion then start publication automatically, in this order:

1. Selected components and Services.
2. Platform (including its Compatibility Check), when selected.
3. Full distribution firmware, when requested.
4. The new signed Feed, when requested.

Unchanged component and Platform preparations retain their previous releases.
A reused signed Feed is not published again. Component-only requests do not
allocate or publish a distribution version. Existing releases and older major
version feeds remain available. This workflow does not deploy Pages.

Validation receipts and the reviewed candidate selection remain in the verified
assembly artifact.

The `release/candidate-ready` status verifies an existing successful assembly
against the exact candidate bytes before stable promotion. It permits only
root Markdown, `docs/`, and `.agents/` changes after assembly. Runtime Markdown,
packaging, assets, and unknown code changes require a new assembly. Promotions
without an active coordinated request can still proceed through normal checks.

## Release assets

A full K2 Unlocked firmware release, for example `v1.2.0`, attaches:

- `k2-unlocked-v1.2.0.zip`
- `k2-unlocked-v1.2.0.zip.sha256`
- `apk-feed-manifest.json`
- `assembly-inputs.json`
- `release-identity.json`

The Platform release includes its Compatibility Check and reusable build assets:

- `rootfs.tar`
- `kernel-bundle.tar`
- `platform-tools.tar`
- `diagnostic-userspace.tar.gz`
- `distribution-assets.json`
- `kernel-test.py`
- `kernel-test.zip`
- `kernel-test.zip.sha256`

Package Feed attaches `apk-feed.tar.gz`, `apk-feed.tar.gz.sha256`, and
`apk-feed-manifest.json`. GitHub provides source archives for published tags.
Release notes remain in the GitHub release description.

## Credentials and deployment

For one-time administrator settings, see
[Set up the release pipeline](release-setup.md). For the separate manual
Pages deployment after publication, see
[Deploy the APK repository](release-orchestration.md#step-6-deploy-and-verify-the-correct-apk-repository).

## Checkpoints and recovery

Before final publication, finalization uploads the prepared distribution notes,
prior release identities, and selected assembly handles as
`release-finalization-plan`. It waits for the uploaded artifact to become visible, then creates an
internal `repo/release-finalization-<request-id>/...` reference. The reference
encodes the assembly run, artifact, approved promotion, and plan artifact IDs.
The saved plan also retains the exact successful assembly attempt.
It points to an existing assembly commit and creates no source commits.

A retry uses these exact handles and prepared distribution notes, even if another assembly succeeds or
`main` advances or the assembly is rerun. New artifact discovery matches the
successful emitting job of the exact run attempt, including inherited successful
jobs on failed-job reruns. Saved IDs are downloaded directly without name-based
selection or asset overwrites. The approved promotion must remain an ancestor of protected
`main`. Existing tags and assets must match exactly. A retry preserves edited release
descriptions and can complete missing draft uploads, but cannot retag or overwrite
different asset bytes.
A checksum mismatch, expired artifact, or missing checkpoint stops publication.
Plan artifacts are retained for 90 days; recover failed requests before their
prepared artifacts expire.

After every selected phase succeeds, finalization records a completion reference
and removes only `repo/release-request-<request-id>` whose commit still equals
the original release orchestration workflow commit. Cleanup uses an atomic Git lease
precondition, so a concurrently reassigned request reference is preserved. A partial failure retains the lease
and checkpoint. To resume an interrupted request, rerun the failed finalizer or
dispatch `finalize-release.yml` on `main` with its existing `request-id`. If the
checkpoint was not saved yet, also supply the successful `assembly-run-id`.

Combined notes use the prepared distribution notes and the reviewed GitHub
release descriptions of components whose versions differ from the prior
published full firmware. Platform and its Compatibility Check share a single
release. Each component has its own section; empty category
headings are omitted. Edit component draft descriptions before finalization.
Finalization does not rescan historical pull requests. Firmware ZIPs, APK bundles, signatures, and prepared component assets
are published without rebuilding them.
