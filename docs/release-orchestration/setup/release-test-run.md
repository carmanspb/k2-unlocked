# Test the release pipeline

Use this runbook to validate the coordinated release workflows after reviewing
and deploying their PRs. It separates preparation from the owner-controlled
integration and publication steps. It does not qualify installation on a printer.

## Before you begin

Complete [Set up the release pipeline](release-setup.md) before testing.
Confirm the shared helpers, source producers, distribution proposal/assembly,
and finalizer workflows have reached their intended protected branches. Apply
protection checks only after those workflows are available.

Record the exact deployed commits, initial component and service versions,
Platform/kernel versions, current signing-key fingerprint, and current
`config/apk-feeds.json` from both distribution branches. Preserve those registry
files to compare archived major entries after testing.

Use the supplied JSON examples from a distribution checkout. They contain the
complete **01 Prepare selected release** interface and are validated by the local
packaging suite. Review the chosen components before dispatching; the workflow
reads their actual channel branches, without synthetic versioning commits.

For the first change/reuse scenario, select a reviewed source change affecting
one service. If the selected branch is unchanged, a no-op is the correct outcome;
that does not demonstrate a version bump. Use an existing approved source PR to
exercise the changed-input path.

## Run local regressions

Run the packaging suite from the distribution checkout:

```sh
K2_TEST_APK_TRANSACTION=1 python3 -B -m unittest discover -s packaging/tests -v
```

Docker must be available for the APK transaction checks. These software checks
cover request selection, checksum/signature verification, retained package
ownership, checkpoint recovery, and release publication mocks. They do not
create GitHub Releases or perform live printer operations.

## Prepare an alpha Services update

Before this partial test, create the first alpha APK repository and finalize
its releases with all components and Platform. See
[Selection examples](../release.md#selection-examples).

1. Confirm `alpha-services.json` selects only Platform Services and leaves
   Platform, full firmware, and force rebuild disabled.
2. Start preparation from the deployed distribution checkout:

   ```sh
   gh workflow run prepare-selected-release.yml \
     --repo carmanspb/k2-unlocked --ref main \
     -f channel=alpha -f platform-services=true
   ```

   The remaining inputs use the workflow defaults, matching the reviewed JSON
   example.

3. Follow **01 Prepare selected release** and its linked source run. Confirm the
   exact run IDs and prepared artifact checksums appear in the retained
   checkpoints. Verify only the affected service payload builds; unaffected
   services retain their versions, hashes, and original build identities.
4. In Package Feed, open **Prepare candidate APK feed**. Inspect the dependency
   map, current `Requires:` declarations, selected Platform, service versions,
   and previous signed APK repository.
   Confirm APK generation has not started before approval.
5. Approve `release-dependencies` in that workflow run. Verify only affected
   APKs rebuild and the signed APK repository passes installation and
   compatibility checks.
6. Review the integration PR opened automatically in K2 Unlocked. Verify its
   package inventory, APK repository checksum, unchanged Platform, signing-key
   pin and older Platform major APK repositories. You can stop here to test
   preparation without assembly.

Platform Services preparation automatically creates a draft release when needed.
Review and edit its release notes while APK preparation continues. Finish the
review before merging the integration PR into `develop`.

## Assemble and inspect the finalized alpha drafts

1. Review and merge the integration PR into K2 Unlocked `develop` when ready
   to assemble and finalize the selected drafts.
2. Check **02 Assemble selected firmware candidate** and **03 Finalize approved
   release** in K2 Unlocked GitHub Actions.
   A Services-only update must not allocate a firmware version or create a
   firmware release.
3. Confirm the Platform Services and Package Feed releases remain drafts,
   include the reviewed release notes, and attach complete assets containing
   both changed and retained service payloads.
4. Compare every selected asset with its preparation receipt. Confirm the active
   request reference is removed only after all required finalization succeeds.
5. Repeat the selection after finalization. With no further changes, expect no
   new service version, APK repository, integration PR, or release. Source collection
   can still run to check current dependency declarations.

A repeat before finalization is a retry of the active request. Use its original
run; it is not the post-release no-change scenario.

## Exercise the remaining cases

Use the following cases after the first alpha path passes:

| Case | Selection | Required evidence |
| --- | --- | --- |
| Multiple components | `beta-components.json` selects Fluidd and Config | After bootstrapping beta, both use develop; unselected packages and Platform are retained; beta Releases remain drafts |
| Full firmware | `alpha-full.json` checks all components and Platform | Firmware version comes from the actual integrated source; all required assets and combined notes match the assembly receipts |
| Compatibility Check reuse | Full firmware with Platform changes and unchanged kernel/checker inputs | Platform updates; checker checksum and original identity are retained; no checker compilation |
| Firmware-only changes | Full firmware enabled, no individual component or Platform selected; all component payloads unchanged | Existing signed APK repository is reused; no APK generation or dependency reapproval; only firmware is released |
| Requirements only | Selected source has unchanged payloads but a changed merged `Requires:` declaration | Current declaration is collected; component versions/assets stay unchanged; the APK repository updates only if its resolved inputs change |
| Stable component | `stable-fluidd.json`, after a stable APK repository exists | Selected source uses main; unselected versions come from main; no alpha/beta packages enter the stable APK repository |
| Full stable | Stable channel with full firmware and the required source selections | Assembly on develop; owner-reviewed promotion to main; matching stable releases publish after promotion |
| Platform major | Platform selected with an explicit approved major | Planned major survives alpha/beta to stable; only the newest Platform major APK repository changes; older major entries and packages remain intact |
| Documentation only | A normal documentation-only PR in each repository | Required statuses succeed; expensive application/kernel/APK stages skip |
| Troubleshooting rebuild | Force rebuild with unchanged selected inputs | Builds run where requested; unchanged-version outputs must match retained bytes; mismatches remain diagnostic failures |

For firmware-only cases, start from a compatible finalized APK repository. For stable cases,
all retained package and Platform versions must be stable. Use the corresponding
approved source changes to exercise each case; do not alter release history just
to force a result.

## Verify retries and unavailable artifacts

Rerun failed jobs of the original request. Verify saved native run IDs and
selected artifact IDs remain the same, including after an unrelated main/develop
advance. Check that inherited successful jobs are used correctly and that a
later failed source-run attempt cannot substitute an artifact for a frozen
successful attempt.

Use local regression fixtures for corrupted archives, checksum mismatches,
forbidden paths, 403 responses, expired CI artifacts, and exact durable-release
fallback. Do not corrupt or delete live published assets or intentionally expire
shared artifacts. A fallback must use the exact selected tag/source/hash; it
must not silently rebuild or choose the latest release.

Cancel a test request through the owner procedure in
[Troubleshoot a release](../release.md#troubleshoot-a-release).
Confirm a later retry does not reopen a cancelled candidate integration PR.

## Record results

For each case, retain the release orchestration, component, Package Feed, assembly, and finalization run
URLs; exact commit and attempt identifiers; approved dependency-plan digest;
selected and reused asset hashes; resulting PR/Release URLs; and the observed
build/cache decisions. Distinguish local mocked checks from hosted workflow
results and live printer qualification.

Keep GitHub Pages publication separate and manual. After its owner-triggered
run, follow the [deployment checks](../release.md#step-6-deploy-and-verify-updates).

- Verify that package notes reflect the reviewed component descriptions.
  Check that APKs sharing a repository and tag share a single entry.
- Confirm that a draft firmware release leaves the previous published
  offer in place. If no release qualifies, expect no metadata for that channel.
- Compare the signed metadata with the published release and verify the
  signature. Check older Platform major APK URLs as well.
- Run the [local firmware tests](../../development/firmware-upgrades.md#local-regression-checks)
  to exercise asset validation and channel selection without publishing.
