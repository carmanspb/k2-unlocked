# Release workflow inputs and controls

This reference documents the GitHub Actions interfaces used by the coordinated
K2 Unlocked release pipeline. For the end-to-end operator procedure, selection
examples, and approvals, see [Release K2 Unlocked](release.md).

A workflow listed as **internal** is dispatched or called by the release orchestration workflow.
Its settings are documented for maintenance and recovery, not as an alternative
way to bypass the release approvals. Branch protection, environment approval,
source identity, and checksum checks apply to manual dispatches as well.

## K2 Unlocked distribution

### 01 Prepare selected release

Run [01 Prepare selected release](https://github.com/carmanspb/k2-unlocked/actions/workflows/prepare-selected-release.yml)
on `main`. Choose the channel and the following inputs.

| Input | Default | When to change it |
| --- | --- | --- |
| `channel` | `alpha` | Choose `alpha`, `beta`, or `stable`. |
| `full-firmware` | Off | Enable to assemble an installable distribution ZIP. Checks all application components unless you select specific components. |
| `release-all-components` | Off | Enable to check all application components for changes. This does not select Platform. |
| `platform` | Off | Enable to prepare Platform, including kernel and Compatibility Check as needed. |
| `approved-platform-major` | Empty | Enter an exact owner-approved major, such as `2.0.0`, only with Platform selected. |
| `force-rebuild` | Off | Rebuild eligible inputs. An exact verified stable draft keeps its original bytes and edited notes. This option does not bump versions. |
| `camera` | Off | Check Camera. |
| `config` | Off | Check printer configurations. |
| `creality-bridge` | Off | Check Creality Bridge. |
| `fluidd` | Off | Check Fluidd. |
| `klipper` | Off | Check Klipper. |
| `mainsail` | Off | Check Mainsail. |
| `moonraker` | Off | Check Moonraker. |
| `platform-services` | Off | Check Platform Services and its individual services. |
| `print-watch` | Off | Check the Print Watch bed-debris model. |
| `print-watch-failed-print` | Off | Check the Print Watch failed-print model. |
| `touchscreen` | Off | Check Touchscreen. |

Select at least one component, Platform, or full firmware. All components
includes the individual application checkboxes, but does not include Platform.

For example, to check Fluidd and Config on the beta channel after the beta
feed has been bootstrapped, use the following dispatch from a checkout with
authenticated GitHub CLI access:

```sh
gh workflow run prepare-selected-release.yml \
  --repo carmanspb/k2-unlocked --ref main \
  -f channel=beta -f fluidd=true -f config=true
```

Unspecified booleans remain false. The complete input JSON fixtures in
[release request tests](../../packaging/tests/fixtures/release-requests/)
provide validated examples of full and partial selections.

### Propose selected release candidate

[Propose selected release candidate](https://github.com/carmanspb/k2-unlocked/actions/workflows/propose-release-candidate.yml)
is an internal dispatch on `main`. It verifies the selection, preserves the
immutable assembly inputs, and opens the distribution integration PR.

| Input | Required | Meaning |
| --- | --- | --- |
| `candidate-json` | Yes | Complete verified candidate JSON, including the channel, requested firmware scope, Platform, component and signed APK repository artifact descriptors, and original request identity. |

The release orchestration workflow or verified Package Feed workflow supplies this JSON. Do not construct
it by guessing source commits, run IDs, artifact IDs, or checksums. Use the
original recorded dispatch receipt for recovery.

### 02 Assemble selected firmware candidate

[02 Assemble selected firmware candidate](https://github.com/carmanspb/k2-unlocked/actions/workflows/assemble-candidate.yml)
has no dispatch inputs. It runs automatically on relevant `develop` changes.
For a manually retried assembly, select `develop`; the workflow reads the
committed selection and active release request. Do not switch branches or
change candidate metadata to make a different assembly look like the original.

### 03 Finalize approved release

[03 Finalize approved release](https://github.com/carmanspb/k2-unlocked/actions/workflows/finalize-release.yml)
normally starts automatically after successful assembly or stable promotion.
Manual dispatch on `main` is for recovery. For stable full firmware the
workflow leaves the verified release as a draft; publish it directly in GitHub.
Alpha and beta firmware remains a prerelease draft until you edit and publish it in GitHub.

| Input | Required | Meaning |
| --- | --- | --- |
| `request-id` | Yes | Numeric run ID of the original **01 Prepare selected release** request, not a PR or finalizer run ID. |
| `assembly-run-id` | Only if a finalization checkpoint does not exist | Numeric run ID of the exact successful trusted distribution assembly for that request. |

When a checkpoint already exists, leave `assembly-run-id` empty. If you supply
it, it must identify the same checkpoint assembly. The saved successful run
attempt and artifact ID remain unchanged.

### 04 Deploy GitHub Pages

[04 Deploy GitHub Pages](https://github.com/carmanspb/k2-unlocked/actions/workflows/pages.yml)
Run it on `main` with owner approval after publishing
stable APKs or stable firmware. It stages approved stable APKs,
signs stable firmware metadata and collects current
published package notes. After deployment, the optional stable Discord webhook
announces changed releases. The pull-request event only validates the feed.
Supply the optional exact stable `release-tag` to verify the current firmware;
leave it empty for package-only or website updates. A pending newer firmware
draft blocks deployment.
See [Deploy and verify updates](release.md#step-6-deploy-and-verify-updates).

### Other distribution workflows

| Workflow | Inputs | Purpose |
| --- | --- | --- |
| [Packaging tests](https://github.com/carmanspb/k2-unlocked/actions/workflows/packaging.yml) | None | Run software and APK-transaction regression checks. |
| [Propose signed APK feed](https://github.com/carmanspb/k2-unlocked/actions/workflows/propose-apk-feed.yml) | None | Scheduled or manual discovery of newer signed stable APK repository snapshots. It proposes registry updates through a PR; it is not the primary coordinated release entry point. |
| Check promotion to main | None; automatic | Verify the promotion source and merge tree. |
| Check selected candidate before promotion | None; automatic | Report exact stable assembly readiness for the promotion. |

## Package Feed

### Prepare candidate APK feed

[Prepare candidate APK feed](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/prepare-release.yml)
runs on Package Feed's `main` branch. The distribution release orchestration workflow supplies its
complete source selection automatically.

| Input | Default | Meaning |
| --- | --- | --- |
| `selection-json` | Required | Complete JSON selection, not just the changed packages. Includes the Platform, every component, channel, prior signed APK repository when available, and coordinated request identity when dispatched by the release orchestration workflow. |
| `dependency-overrides-json` | `{}` | Replacement dependency rows for specific packages. Leave empty for normal releases. |

An override maps a package name to its complete replacement dependency list.
For example, a diagnostic dependency plan could use:

```json
{
  "k2-unlocked-config": ["k2-application-settings>=0.1.0_alpha1-r0"]
}
```

The example illustrates the format; use the actual reviewed selected package
names and versions. An empty array removes that package's dependency list.
Unlisted rows remain automatically resolved. The plan still requires a new
approval and must satisfy provider ancestry and compatibility checks.

A manual Feed dispatch with altered inputs cannot satisfy the automatic
coordinated handoff's original dispatch receipt. See
[Correct a rejected dependency plan](release.md#correct-a-rejected-dependency-plan)
before using this input. The [source selection schema and diagnostics](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/docs/apk-packaging/approved-candidate-feed.md)
describe the detailed JSON contract.

### 04 Deploy testing APK feeds

[04 Deploy testing APK feeds](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/development-pages.yml)
Run it manually on Package Feed's `main` after finalization and owner
publication of any full testing firmware. Select the optional
`notification-channel` and exact `release-tag` when announcing firmware;
leave the tag empty for package-only or website updates. Both testing
channels are staged and a pending newer draft in either blocks deployment. It reads
the distribution's reviewed `develop` registry with trusted `main` tooling,
verifies the exact signed draft assets, signs testing firmware metadata,
collects current component notes including drafts, and deploys populated
alpha and beta channels together with the reviewed development website to the
testing domain. After deployment, the optional testing Discord webhook
announces changed alpha or beta releases. Stable distribution metadata and APK
repositories are excluded.

### Build test APK feed

[Build test APK feed](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/build-feed.yml)
is for isolated APK-builder diagnostics. It is not the production repository
signing, publication, or release-coordination workflow.

| Input | Default | Meaning |
| --- | --- | --- |
| `test-alpine` | `3.24.4` | Alpine version for isolated APK diagnostics. |
| `service-tag` | Empty | Exact published Platform Services tag; blank selects the latest stable. |
| `component-tags` | `{}` | JSON map of explicit published component tags. |
| `test-projects` | Empty | Space-separated configured project names; blank uses the workflow's test default. |

This workflow exercises package construction without creating a release or
deploying a production feed. To diagnose a full APK rebuild with approved
candidate sources, the standalone candidate Feed tooling also permits
omitting its `previous_feed` reuse baseline before collecting and reviewing
sources. That is an expert diagnostic, not a change to the published registry
or a coordinated release retry.

### Publish assembled component releases

[Publish assembled component releases](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/publish-prepared-components.yml)
is an internal or authorized recovery path. The normal coordinated finalizer
uses verified publication tooling directly. Do not run this instead of the
release orchestration workflow's review and promotion steps.

| Input | Manual dispatch | Reusable call | Meaning |
| --- | --- | --- | --- |
| `assembly-run-id` | Required | Required | Successful distribution assembly run ID. |
| `projects-json` | Required | Required | JSON array of exact configured component project names. |
| `promotion-sha` | Not exposed | Empty | Approved stable promotion commit, if applicable. |
| `assembly-run-attempt` | Not exposed | Empty | Saved successful assembly attempt. |
| `assembly-artifact-id` | Not exposed | Empty | Saved exact firmware candidate artifact ID. |

### Internal Feed workflows

The following interfaces are called by other workflows rather than routinely
run by a release engineer. Source descriptors and tooling refs must come
from the calling workflow or its saved checkpoint.

| Workflow | Inputs and defaults |
| --- | --- |
| Prepare reusable component candidate | `channel` (required), `package` (required configured package name), `architecture` (required target architecture), `force-rebuild` (false), `initial-version` (empty), `request_id` (empty optional trace identifier). |
| Review package dependencies | `sources-artifact` (required artifact containing the complete package source map), `builder-image` (required pinned Alpine image digest), `tooling-ref` (pinned shared dependency-planning implementation; retain the declared default unless intentionally updating tooling). |
| Start selected component preparations | `request-json` (required exact versioned release request), `tooling-ref` (pinned preparation implementation). |
| Wait for selected component preparations | `artifact-id` (required exact checkpoint artifact ID from this release orchestration run), `repositories` (required selected repository names for Actions read access), `tooling-ref` (pinned preparation implementation). |
| Hand off approved candidate feed | None; triggered by a successful Feed preparation. Verifies the original dispatch receipt and approved signed sources. |
| Check release branches | None; reusable protection checks. |
| Verify shared version calculation | None; manual or automatic versioning regression checks. |
| Package Feed CI | None; package and release metadata regression checks. |

The precise pinned defaults for `tooling-ref` live in the corresponding
workflow definitions. They are immutable code revisions, not release versions
or values to replace with a moving branch.

## Application component preparation

The following repositories expose **01 Prepare release assets**:

- [Camera](https://github.com/carmanspb/k2-unlocked-camera/actions/workflows/prepare-release.yml)
- [Config](https://github.com/carmanspb/k2-unlocked-config/actions/workflows/prepare-release.yml)
- [Creality Bridge](https://github.com/carmanspb/k2-unlocked-creality-bridge/actions/workflows/prepare-release.yml)
- [Fluidd](https://github.com/carmanspb/k2-unlocked-fluidd/actions/workflows/prepare-release.yml)
- [Klipper](https://github.com/carmanspb/k2-unlocked-klipper/actions/workflows/prepare-release.yml)
- [Mainsail](https://github.com/carmanspb/k2-unlocked-mainsail/actions/workflows/prepare-release.yml)
- [Moonraker](https://github.com/carmanspb/k2-unlocked-moonraker/actions/workflows/prepare-release.yml)
- [Touchscreen](https://github.com/carmanspb/k2-unlocked-touchscreen/actions/workflows/prepare-release.yml)

All eight use the same interface. The release orchestration workflow supplies these
inputs automatically; run an individual workflow only for preparation
or recovery of its source assets.

| Input | Default | Meaning |
| --- | --- | --- |
| `channel` | `alpha` | Select alpha or beta on `develop`; `main` prepares stable. Select the branch appropriate to the requested release. |
| `force-rebuild` | False | Rebuild eligible payloads. Preserve matching stable drafts and require unchanged version checksums to match. |
| `initial-version` | Empty | One-time owner-selected initial semantic version, without the tag prefix. Leave empty after the baseline is configured. |
| `request_id` | Empty | Optional orchestration trace identifier. The release orchestration workflow supplies it when applicable; leave empty for a standalone diagnostic. |

The workflow prepares verified component assets and a reviewable draft for
a changed component. It does not publish a stable release. A standalone
preparation does not update the signed feed or automatically assemble firmware.

## Platform Services preparation

### 01 Prepare release assets

[Platform Services: 01 Prepare release assets](https://github.com/carmanspb/k2-unlocked-platform-services/actions/workflows/prepare-release.yml)
has additional service version inputs.

| Input | Default | Meaning |
| --- | --- | --- |
| `channel` | `alpha` | Alpha or beta on `develop`; stable on `main`. |
| `initial-version` | Empty | One-time initial aggregate Platform Services version, without `v`. |
| `initial-versions` | `{}` | Initial semantic version map for services that have no release baseline. Repository variable `K2_INITIAL_SERVICE_VERSIONS` supplies the configured defaults. |
| `highlights` | Empty | Optional user-facing highlights for the aggregate draft notes. |
| `force-rebuild` | False | Rebuild service payloads rather than restoring cached ones. |

For an initial migration, a complete map can look like this. Use the versions
approved by the owner rather than copying the example values into an existing
release history.

```json
{
  "k2-application-settings": "0.1.0",
  "k2-boot-cleanup": "0.1.0",
  "k2-bootsplash": "0.1.0",
  "k2-data-layout": "0.1.0",
  "k2-network": "0.1.0",
  "k2-unlocked-ngnix-config": "0.1.0",
  "k2-system": "0.1.0"
}
```

The service map uses the exact service names from the repository and Package
Feed project inventory. Partial map overrides supplement the configured
initial versions; do not use them to bump an established service version.
The aggregate release retains unchanged services and contains the full service
collection.

### Internal - Calculate service versions

[Internal - Calculate service versions](https://github.com/carmanspb/k2-unlocked-platform-services/actions/workflows/service-versions.yml)
supports reusable calls and diagnostic dispatches. It computes individual
service identities; it does not publish releases.

| Input | Default | Meaning |
| --- | --- | --- |
| `source-sha` | Empty | Effective exact source commit; defaults to the workflow commit. |
| `baseline-artifact` | Empty | Optional verified service baseline artifact in this workflow run. |
| `channel` | `stable` | Alpha, beta, or stable version selection. |
| `initial-versions` | `{}` | Initial service-to-version map for services that have no release baseline. |

## Platform preparation and publication

### 01 Prepare release assets

[Platform: 01 Prepare release assets](https://github.com/carmanspb/k2-unlocked-platform/actions/workflows/prepare-release.yml)
prepares the complete Platform inventory, including Compatibility Check.

| Input | Default | Meaning |
| --- | --- | --- |
| `channel` | Required | Alpha or beta on `develop`, stable on `main`. |
| `force-rebuild` | False | Rebuild all Platform layers without restoring cached or released artifacts. |
| `initial-version` | Empty | Initial Platform semantic version before any release baseline exists. |
| `approved-major-version` | Empty | Exact owner-approved new major, such as `2.0.0`; select only deliberately. |
| `version` | Empty | Expected full version selected by coordinated planning. A mismatch stops preparation. |
| `source-sha` | Empty | Expected exact source commit from coordinated planning. A mismatch stops preparation. |

The initial kernel and Compatibility Check versions are repository variables,
not inputs to this workflow. See
[Platform versioning](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/development/platform-versioning.md)
for component build and layer reuse details. Use **Release Compatibility Check** to verify the
latest stable kernel against a new checker. Leave publication off to preview.
Enable publication on main for a standalone release. The optional Platform
tag checks the expected stable version during coordinated publication.

### Build Platform artifacts

This internal reusable workflow supplies the layer builds. It has no ordinary
manual dispatch. Its caller provides these controls:

| Input | Default | Meaning |
| --- | --- | --- |
| `release-version` | Empty | Selected Platform version for a release draft build. |
| `source-sha` | Empty | Verified canonical release source commit. |
| `force-rebuild` | False | Ignore restored build and release artifacts. |
| `release-required` | True | Whether changed inputs require a new Platform release. |
| `prepare-release-assets` | False | Produce the flat verified distribution asset inventory for assembly. |
| `approved-major-version` | Empty | Owner-approved major version. |
| `extended-validation` | False | Enable the additional release validation path. |
| `rebuild-stage` | Empty | Request a targeted layer rebuild. Valid layer names are `kernel`, `alpine`, `linux-base`, `platform`, `diagnostic-userspace`, `compatibility-rootfs`, and `compatibility-bundle`. |

Changing a parent layer can invalidate dependent layers. Unchanged layer
fingerprints remain eligible for reuse.

### Publish assembled Platform release

[Publish assembled Platform release](https://github.com/carmanspb/k2-unlocked-platform/actions/workflows/publish.yml)
is an authorized recovery or reusable publication path. It verifies the exact
selected Platform and successful firmware assembly before publication.

| Input | Manual dispatch | Reusable call | Meaning |
| --- | --- | --- | --- |
| `platform-candidate` | Required | Required | Verified JSON Platform candidate descriptor from preparation. |
| `assembly-run-id` | Required | Required | Successful distribution assembly run ID. |
| `highlights` | Empty | Empty | Optional user-facing highlights for generated Platform notes. |
| `previous-tag` | Empty | Empty | Optional previous release tag for categorized notes. |
| `promotion-sha` | Not exposed | Empty | Approved stable promotion snapshot. |
| `assembly-run-attempt` | Not exposed | Empty | Saved successful assembly attempt. |
| `assembly-artifact-id` | Not exposed | Empty | Saved exact firmware candidate artifact ID. |

The distribution finalizer records the kernel tag when publishing Platform.
Stable full releases also run the independent Compatibility Check workflow.
Do not dispatch a new standalone publication to replace an already finalized
Platform version.

**Test kernel boot compatibility (ARM emulation)** has no dispatch inputs.
Its emulated checks are diagnostic and do not replace printer hardware
qualification. Regular Platform and component PR checks are separate from
the coordinated release controls described here.
