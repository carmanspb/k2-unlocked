# Release finalization and recovery

For the operator workflow, see [Release K2 Unlocked](release.md).
**03 Finalize approved release** completes the selected releases using their
verified assets. Changed application components create drafts during
preparation. Platform creates its release during finalization.

## Approval and publication

A successful **02 Assemble selected firmware candidate** run automatically
starts **03 Finalize approved release** in K2 Unlocked GitHub Actions.
For alpha or beta, the workflow keeps component and Feed releases as drafts
and prepares approved full firmware as a prerelease draft when selected.
For stable,
it opens or reuses a promotion PR from `develop` to `main`. When the owner
merges that PR, finalization processes the selected releases in this order:

1. Selected components and Services.
2. Platform, when selected.
3. Compatibility Check for every stable full firmware release, even with a retained Platform.
4. Full distribution firmware as a GitHub draft, when requested.
5. The new signed APK repository in Package Feed, when requested.

Finalization dispatches **Release Compatibility Check** on Platform main and
waits for that exact run. It requires the selected Platform version to match
the latest published stable Platform. A mismatch or failed check stops firmware
and Feed publication. Inspect the linked checker run before resuming. Unchanged
checker inputs reuse the previous release. To update only the checker, run the
same Platform workflow manually with publication enabled on main.

Unchanged component and Platform preparations retain their previous releases.
An unchanged signed APK repository is not released again. A component-only
release does not change the K2 Unlocked firmware version. Existing releases
and older Platform major APK repositories remain available. After alpha or beta
distribution publication, review, edit and publish the prerelease draft in GitHub. Then manually deploy
testing Pages, including the reviewed development website. For
stable full firmware, review the draft,
edit its notes and publish it directly in [GitHub Releases](https://github.com/carmanspb/k2-unlocked/releases).
Then run production Pages manually.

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
- `updater.cpio.gz`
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
[Set up the release pipeline](setup/release-setup.md). For the separate manual
Pages deployment after publication, see
[Deploy and verify updates](release.md#step-6-deploy-and-verify-updates).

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
different asset bytes. Retrying stable full firmware finalization does not publish
a draft or modify a release that the owner has already published.
A checksum mismatch, expired artifact, or missing checkpoint stops publication.
Plan artifacts are retained for 90 days; recover failed requests before their
prepared artifacts expire.

After every selected phase succeeds, finalization removes the exact request and checkpoint references in one atomic operation. The cleanup checks both expected commits and leaves no internal release branches behind. A partial failure retains the lease and checkpoint. To resume an interrupted request, rerun the failed jobs or
run **03 Finalize approved release** from `main` with its existing `request-id`. If the
checkpoint was not saved yet, also supply the successful `assembly-run-id`.

Combined notes use the prepared distribution notes and the reviewed GitHub
release descriptions of components whose versions differ from the prior
published full firmware. Finalization generates an initial summary from the
reviewed notes, followed by the component sections. The Compatibility Check
has its own release and version. Empty category headings are omitted. Finish editing component draft release notes before reviewing and merging the
K2 Unlocked integration PR into `develop`.
Finalization does not rescan historical pull requests. Firmware ZIPs, APK bundles, signatures, and prepared component assets
are published without rebuilding them.
