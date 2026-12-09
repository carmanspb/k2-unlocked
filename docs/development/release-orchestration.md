# Run the K2 Unlocked release pipeline

This playbook is for developers and release engineers who prepare, review,
publish, and troubleshoot K2 Unlocked releases. Start here for any component or
firmware release. Use the release orchestration workflow rather than starting individual
component workflows unless you are diagnosing a failure.

The [workflow input reference](release-workflow-options.md) lists every
release-related workflow input, including internal and recovery workflows.

## Choose the release channel

A release channel determines which source branches are eligible, which signed
APK repository is updated, and whether GitHub Releases are published.

| Decision | Alpha | Beta | Stable |
| --- | --- | --- | --- |
| Source branches in the component and Platform repositories | `develop` | `develop` | `main` |
| Release orchestration workflow branch (K2 Unlocked) | `main` | `main` | `main` |
| Approved feed baseline | Distribution `develop`, alpha entry | Distribution `develop`, beta entry | Distribution `main`, stable entry |
| Version example | `1.2.0-alpha.1`, then `alpha.2` | `1.2.0-beta.1`, then `beta.2` | `1.2.0` |
| Firmware integration and assembly | `develop` | `develop` | `develop` |
| Distribution promotion required for publication | No | No | Yes, `develop` → `main` |
| GitHub Release visibility | Draft | Draft | Published after promotion |
| APK publication | Manual testing Pages deployment | Manual testing Pages deployment | Manual stable Pages deployment |

Always select `main` in the GitHub **Use workflow from** branch selector
when running **01 Prepare selected release**. Select the release channel in
the separate **Channel** input. The workflow uses this input to choose the
component and Platform source branches; choosing `develop` in the GitHub
branch selector skips release orchestration.

Alpha and beta are separate channels, not steps that automatically promote a
prerelease into stable. A stable request selects stable source versions and
builds or reuses stable artifacts; it does not publish prerelease packages
as stable. Before a stable request, promote the approved source changes in
each selected component repository from `develop` to `main`. For forks,
integrate upstream updates through the component's upstream branch and
`develop` before promoting to `main`.

Drafts are not public GitHub Releases. The public stable installer cannot
download a draft. Selecting an explicit published tag does not grant access
to a private draft. Testing Pages can publish signed alpha or beta APKs from
the finalized drafts using the release App, independently of stable Pages.

## Before you begin

Complete these one-time repository settings before the first release:

1. Install the release GitHub App on the distribution, Package Feed, Platform,
   and all participating component repositories. The App needs Actions,
   Contents, Pull requests, and Environments access appropriate to its
   [publication and approval roles](release-finalization.md#credentials-and-deployment).
   Workflows mint narrower access tokens for each task.
2. Set the repository variable `K2_RELEASE_APP_ID`. Store
   `K2_RELEASE_APP_PRIVATE_KEY` in the `release-orchestration` environment in
   the relevant orchestration repositories. Limit access to trusted `main`
   and do not add a routine approval to that environment.
3. Configure Package Feed's `release-dependencies` environment with an
   authorized required reviewer. If the release engineer is also the
   reviewer, allow self-review. Keep this approval separate from
   `release-orchestration`.
4. Store `APK_SIGNING_PRIVATE_KEY` in Package Feed's `package-signing`
   environment. Verify its public counterpart matches
   `config/k2-unlocked.rsa.pub` and the signing-key fingerprint in
   `config/apk-feeds.json`. Never include the private key in Git or artifacts.
5. Configure the initial semantic versions in the appropriate repositories.
   These are migration baselines, not values to increment manually.

   | Repository | Variables |
   | --- | --- |
   | K2 Unlocked and application components | `K2_INITIAL_VERSION` |
   | Platform Services | `K2_INITIAL_VERSION`, `K2_INITIAL_SERVICE_VERSIONS` (JSON map) |
   | Platform | `K2_INITIAL_PLATFORM_VERSION`, `K2_INITIAL_KERNEL_VERSION`, `K2_INITIAL_COMPATIBILITY_VERSION` |

6. Protect `main` and `develop` as described in
   [repository protection](repository-protection.md). Keep owner-reviewed
   promotion to `main`; preserve upstream branches in forks. Deploy shared
   workflow fixes and their pinned references before requiring new checks.
7. Configure stable GitHub Pages in K2 Unlocked and testing GitHub Pages in
   Package Feed. Both use Actions as the publication source and their
   respective custom domains.

Before each release, confirm no other coordinated release request is active,
all intended source PRs have merged into the channel's source branches, and
their required checks have passed. Review `config/apk-feeds.json` on the
appropriate distribution branch. An empty channel is valid only for
bootstrap. Do not clear existing feed entries to force a new version.

## How versions and builds are selected

Use Conventional Commit PR titles and preserve their meaning in the resulting
merge commits. The shared semantic versioning action uses the relevant source
changes since the release baseline.

| Title example | Version effect on a changed payload |
| --- | --- |
| `feat(camera): Add a preview option` | Minor |
| `fix(camera): Correct reconnect behavior` | Patch |
| `perf(camera): Improve preview latency` | Patch |
| `feat(api)!: Change the control interface` or a `BREAKING CHANGE:` footer | Major |
| `docs:`, `ci:`, `test:` without shipped changes | No release |

Release selection uses changed paths, not PR title or labels. A build input
change can require a new payload even when its title uses an internal prefix.
Documentation and administrative CI changes alone do not justify a component
release. See [package releases](package-releases.md#versioning-and-build-reuse)
for the shared version and package rules.

The owner explicitly approves a Platform major; breaking-change syntax does not
authorize a Platform major by itself. Define an initial kernel and
Compatibility Check version through repository variables. CI computes later
versions from their own changes. Every Platform release includes the
Compatibility Check; there is no separate Compatibility Check publication.
A kernel change invalidates the dependent checker layers. A checker change
requires a Platform release, but unchanged kernel and base layers can be
reused. A Platform-only change can retain the exact previous checker bytes.

CI reuses the verified signed feed, existing release or draft assets, and
matching layer or build caches where their input identities allow it. Platform
Services computes versions for its individual services; a changed service
does not bump unrelated services, and the aggregate release attaches their
complete set of assets. Unselected components retain their exact approved
versions. Release assets provide durable baselines; CI artifacts and caches
have finite retention.

## Select a release

Open [01 Prepare selected release](https://github.com/carmanspb/k2-unlocked/actions/workflows/prepare-selected-release.yml)
in K2 Unlocked, choose **Run workflow**, and select branch `main`. Choose the
channel and the following inputs.

| Input | Default | When to change it |
| --- | --- | --- |
| `channel` | `alpha` | Choose `alpha`, `beta`, or `stable`. |
| `full-firmware` | Off | Enable to assemble an installable distribution ZIP in addition to package updates. |
| `release-all-components` | Off | Enable to check all application components for changes. This does not select Platform. |
| `platform` | Off | Enable to prepare Platform, including kernel and Compatibility Check as needed. |
| `approved-platform-major` | Empty | Enter an exact owner-approved major, such as `2.0.0`, only with Platform selected. |
| `force-rebuild` | Off | Bypass selected source build reuse for diagnostics. It does not force a version bump or a new release. |
| `camera` | Off | Check Camera. |
| `config` | Off | Check printer configurations. |
| `creality-bridge` | Off | Check Creality Bridge. |
| `fluidd` | Off | Check Fluidd. |
| `klipper` | Off | Check Klipper. |
| `mainsail` | Off | Check Mainsail. |
| `moonraker` | Off | Check Moonraker. |
| `platform-services` | Off | Check Platform Services and its individual services. |
| `touchscreen` | Off | Check Touchscreen. |

Select at least one component, Platform, or full firmware. Selecting
`release-all-components` makes individual checkboxes redundant.

### Selection examples

The following examples apply to any channel. Leave unlisted booleans off and
leave the approved major empty unless the row says otherwise.

| Scenario | Checkboxes and values | Expected result |
| --- | --- | --- |
| First release of an empty channel | All components, Platform, full firmware | Complete initial signed feed and firmware. A first feed needs Platform and every component, even if another channel has a baseline. |
| Routine complete firmware release | All components, Platform, full firmware | Check every source; reuse unchanged components and layers; create firmware if needed. |
| One application update | For example, Fluidd only | New Fluidd release if its payload changed; signed feed update; no firmware ZIP. |
| Multiple application updates | For example, Fluidd and Config | Check both sources; reuse the rest; publish one updated signed feed. |
| Application updates plus firmware | Selected applications, full firmware | Updated packages and a complete installable firmware ZIP. |
| Platform or checker update | Platform, optionally full firmware | New Platform version if necessary, complete Platform assets, compatible updated feed; ZIP only if requested. |
| Firmware-only change | Full firmware only | Reuse the exact approved feed and component versions; assemble firmware if distribution inputs changed. |
| New Platform major | Platform, all components, full firmware, approved major | Validate the new-major feed; keep older major feeds unchanged. |
| Rebuild every source for diagnostics | All components, Platform, full firmware, force rebuild | Rebuild selected component payloads and Platform layers; verify unchanged identities; APK reuse and no-op rules still apply. |
| Rebuild one source for diagnostics | Selected component, force rebuild | Exercise that component's build without requiring unrelated source builds. |
| Nothing changed | Any valid normal selection | No new version, feed, integration PR, or release when all selected inputs and requested firmware are unchanged. |

For example, to start a full stable release from a terminal with authenticated
GitHub CLI access, run:

```sh
gh workflow run prepare-selected-release.yml \
  --repo carmanspb/k2-unlocked --ref main \
  -f channel=stable -f release-all-components=true \
  -f platform=true -f full-firmware=true
```

For a full diagnostic source rebuild, add `-f force-rebuild=true`. For an
ordinary stable release, leave the flag off.

A partial release requires a finalized baseline for its channel. If the
channel is empty, start with all components and Platform. For ordinary releases,
leave force rebuild off. It is a diagnostic control, not a mechanism for
replacing existing assets or forcing a release of unchanged source code.

For focused APK builder diagnostics that intentionally avoid the prior APK
reuse baseline, see [Build test APK feed](release-workflow-options.md#build-test-apk-feed).
Do not remove the published registry or override an existing version to force
a rebuild.

## Follow the workflow

The following diagrams separate owner actions from automatic steps. A full
firmware request assembles a ZIP; a component-only request validates the
complete signed package set without allocating a distribution firmware version.

### Stable full or partial release

```mermaid
flowchart TD
    A["Owner: promote selected source repositories to main"] --> B["Owner: start 01 Prepare selected release on main"]
    B --> C["Calculate versions, build or reuse sources, create component drafts"]
    C --> D["Owner: review and edit component release notes"]
    D --> E{"Signed feed needs an update?"}
    E -->|Yes| F["Resolve dependency map"]
    F --> G["Owner: approve dependency map"]
    G --> H["Build or reuse APKs; sign and verify feed"]
    E -->|No, firmware requested| I["Reuse approved signed feed"]
    H --> J["Create integration PR to develop"]
    I --> J
    E -->|No, all inputs unchanged| N["Finish without new release"]
    J --> K["Owner: review and merge integration PR"]
    K --> L["02 Assemble selected firmware candidate on develop"]
    L --> M["Validate APK set; assemble ZIP if requested"]
    M --> P["Owner: review and merge develop to main"]
    P --> Q["03 Finalize approved release"]
    Q --> R["Publish selected stable releases, firmware if requested, Feed last"]
    R --> S["Owner: run stable Pages deployment if feed changed"]
```

After preparation, review the source drafts, approve the dependencies if a
feed changed, and merge the integration PR into `develop`. After successful
assembly, approve the separate promotion to `main`. Stable releases publish
automatically after the verified promotion. Deploy the stable feed manually.

### Alpha or beta full or partial release

```mermaid
flowchart TD
    A["Owner: merge intended component changes to develop"] --> B["Owner: start 01 Prepare selected release on main"]
    B --> C["Prepare selected develop sources; create component drafts"]
    C --> D["Owner: review and edit component release notes"]
    D --> E{"Testing feed needs an update?"}
    E -->|Yes| F["Resolve dependency map"]
    F --> G["Owner: approve dependency map"]
    G --> H["Build or reuse APKs; sign and verify testing feed"]
    E -->|No, firmware requested| I["Reuse approved testing feed"]
    H --> J["Create integration PR to develop"]
    I --> J
    E -->|No, all inputs unchanged| N["Finish without new release"]
    J --> K["Owner: review and merge integration PR"]
    K --> L["02 Assemble selected firmware candidate on develop"]
    L --> M["Validate APK set; assemble ZIP if requested"]
    M --> Q["03 Finalize approved release"]
    Q --> R["Complete selected releases as drafts; Feed last"]
    R --> S["Owner: run testing Pages deployment if feed changed"]
```

Do not promote the prerelease to distribution `main` to publish it.
Alpha and beta follow the same sequence but use independent channel baselines
and prerelease version sequences. Neither workflow deploys stable Pages.

## Step 1: Prepare and review source releases

1. Start **01 Prepare selected release** using the chosen inputs.
2. Open the release orchestration job summary. Record the request run ID, the selected
   components, and the links to their preparation runs. The release orchestration workflow does
   not wait indefinitely for the downstream dependency approval.
3. Check each selected source preparation. Confirm the channel, version, exact
   source commit, and artifact ID and checksum match the selection. Unchanged
   inputs may reuse a previous release or draft without preparing a new one.
4. Inspect changed application component drafts in each repository's
   **Releases** page. The draft contains the durable payload and categorized
   description; it does not publish a stable version or need a tag at this
   stage.
5. Edit each draft description directly in GitHub. Correct inaccurate
   categories, remove internal changes, add migration instructions for breaking
   changes, and check the actual shipped version. Do this before approving
   dependencies or merging the integration PR. See
   [review release notes](release-notes.md).
6. Inspect Platform preparation if selected. Confirm its version, kernel and
   Compatibility Check versions, layer reuse decisions, and complete verified
   `platform-release-assets` artifact. Platform's GitHub draft is created
   during finalization, not during this source preparation.

**Stop if:** any selected source failed, an unexpected version was allocated, an
asset checksum differs, or a requested dependency provider change is not in
the selected source. Correct the source PR or version configuration first.
Do not publish a component draft manually to turn a failed preparation green.

## Step 2: Review and approve dependencies

For a new feed, the release orchestration workflow dispatches
[Prepare candidate APK feed](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/prepare-release.yml).
Open the linked run and find the resolved dependency map in its job summary.
APK generation waits for the separate `release-dependencies` environment.

Review all of the following:

- Selected Platform version, major, source commit, and root filesystem hash.
- Complete package inventory and APK versions, including independently
  versioned Platform Services.
- Merged `Requires:` declarations, unconditional default dependencies,
  provider version floors, and any override rows.
- Both directions of coordinated dependencies, such as Config and Klipper.
  Circular dependencies alone are not an error; APK installs the validated
  coordinated group in one transaction.
- Retained package versions and unchanged archived Platform major feeds.
- Source and asset checksums, and the canonical dependency plan digest.

To approve, open the waiting run and choose **Review deployments**, select
`release-dependencies`, and approve. To reject, choose **Reject** in the same
review dialog. Do not bypass the environment or cancel a run merely because
approval is pending.

After approval, CI re-verifies the exact selected inputs and approved plan,
builds only affected APKs, reuses matching APKs, checks installation and
applicable upgrades, then signs and verifies the complete feed. The resulting
candidate contains `apk-feed.tar.gz` and its checksum. If the verified feed
is unchanged, the release orchestration workflow can skip this step and proceed to firmware
integration; no new dependency approval is needed.

### Correct a rejected dependency plan

Determine whether the correction belongs to a component's merged `Requires:`
declaration or Package Feed's shared default dependency configuration.
Make and promote the appropriate reviewed source change. Changing a provider,
version, or dependency map invalidates the previous approval.

For a standalone diagnostic, Package Feed supports a replacement dependency
map in the `dependency-overrides-json` dispatch input. It verifies the same
prepared source artifacts and displays the revised map for fresh approval.
See the [dependency review guide](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/docs/approved-candidate-feed.md#correct-a-dependency-plan).

> [!IMPORTANT]
> The automatic coordinated handoff also requires an exact native release orchestration
> dispatch receipt. A manually dispatched Feed run with edited override inputs
> does not match that receipt. Treat this as a diagnostic path, not a supported
> way to complete an active coordinated release. To complete a corrected
> coordinated release, abandon the rejected request safely, merge the source
> or shared dependency correction, and start a new request. Do not falsify a
> dispatch receipt or bypass source verification.

The prepared drafts and valid build caches remain reusable. Deleting releases
or forcing a full component rebuild is not required for a dependency-only
correction.

## Step 3: Review and merge the integration PR

After the signed feed succeeds, Package Feed automatically hands off the exact
candidate. The distribution verifies source and feed checksums and opens an
integration PR to `develop`. For a firmware-only request, the release orchestration workflow
proposes the unchanged feed directly.

Review the PR and its checks:

1. Confirm `config/release-candidate.json` identifies the intended request,
   channel, selected Platform, component sources, and exact signed feed.
2. Confirm `config/apk-feeds.json` updates only the active channel and newest
   Platform major. The signing key pin and other channel/major entries must
   remain unchanged.
3. Check that source versions and dependency approval match the reviewed
   selection. Inspect the Pages validation and packaging checks.
4. Verify the PR is mergeable and merge it into `develop` using the repository
   rules. The owner performs the merge.

Do not manually change candidate checksums or source handles in this PR.
If the selection is wrong, correct and reprepare the originating request.

## Step 4: Assemble and validate

Merging the integration PR triggers
[02 Assemble selected firmware candidate](https://github.com/carmanspb/k2-unlocked/actions/workflows/assemble-candidate.yml)
on `develop`.

For a full firmware request, CI assembles the selected Platform, kernel and
tools, installs the exact approved APK set into the staged filesystem, checks
the resulting installation, and prepares the firmware ZIP and checksum. The
firmware ZIP includes the installation scripts, boot and root filesystem
images, internal manifest, and license files.

For a component-only request, CI validates the package selection and
installation against Platform but does not allocate a firmware version or
package the firmware ZIP.

Verify the successful assembly run and its `firmware-candidate` artifact.
Check the assembly input manifest, release identity, root filesystem and slot
validation records when applicable. Record the successful assembly run ID and
attempt. CI verification is not a live printer compatibility or installation
test.

## Step 5: Finalize

- **Stable:** After successful assembly, the finalizer opens or reuses a
  promotion PR from distribution `develop` to `main`. Review the exact
  candidate-readiness status and merge the PR as the owner. Finalization
  verifies the approved promotion and matching assembly before publication.
- **Alpha or beta:** After successful assembly, finalization starts
  automatically. No main promotion is required.

The [03 Finalize approved release](https://github.com/carmanspb/k2-unlocked/actions/workflows/finalize-release.yml)
workflow saves an immutable plan before publication. It then completes the
selected application releases, Platform if selected, K2 Unlocked firmware if
requested, and the signed Feed last. Stable releases publish; alpha and beta
remain drafts. The finalizer retains unchanged releases and never rebuilds the
selected bytes.

Review the resulting release descriptions. The distribution combines the
prepared distribution notes with the reviewed descriptions of changed
components, grouped by component. Platform and its Compatibility Check share
one release. There is no component-version summary table. Platform and final
distribution descriptions first become available at finalization; there is no
separate approval gate for them. Edit these descriptions directly if needed.
An edit after finalization does not automatically regenerate another release's
description.

Check that the finalizer succeeded and the active
`repo/release-request-<run-id>` reference has been removed. Compare release
asset digests with the verified preparation and assembly records.

### Expected release attachments

For an example stable tag `v1.2.0`, K2 Unlocked's full firmware release
contains these five attachments:

- `k2-unlocked-v1.2.0.zip`
- `k2-unlocked-v1.2.0.zip.sha256`
- `apk-feed-manifest.json`
- `assembly-inputs.json`
- `release-identity.json`

Platform contains the complete verified asset set:

- `rootfs.tar`
- `kernel-bundle.tar`
- `platform-tools.tar`
- `diagnostic-userspace.tar.gz`
- `distribution-assets.json`
- `kernel-test.py`
- `kernel-test.zip`
- `kernel-test.zip.sha256`

Package Feed contains `apk-feed.tar.gz`, `apk-feed.tar.gz.sha256`, and
`apk-feed-manifest.json`. The signed bundle includes its repository index,
packages, public key, and manifest. Application releases contain their exact
packaged payloads and required source metadata. Release descriptions are
GitHub metadata, not duplicate notes files. GitHub provides source archives
for published tags.

## Step 6: Deploy and verify the correct APK feed

Publication is a separate manual operation. Run it only after finalization,
and only when the channel's approved feed has changed.

| Channel | Repository and workflow | Source registry | Index URL for Platform major 1 |
| --- | --- | --- | --- |
| Stable | K2 Unlocked: [04 Deploy GitHub Pages](https://github.com/carmanspb/k2-unlocked/actions/workflows/pages.yml) | `main` stable entries | `https://k2unlocked.org/apk/v1/armv7/Packages.adb` |
| Alpha | Package Feed: [04 Deploy testing APK feeds](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/development-pages.yml) | `develop` alpha entries | `https://dev.k2unlocked.org/alpha/v1/armv7/Packages.adb` |
| Beta | Same testing Pages workflow | `develop` beta entries | `https://dev.k2unlocked.org/beta/v1/armv7/Packages.adb` |

The URLs illustrate the path layout, not a promise that major 1 exists.
Substitute the actual Platform major. Run either workflow on its
repository's `main` branch; neither takes additional inputs. The testing
workflow stages both populated prerelease channels into one testing site.
It never writes the production Pages site.

Verify the deployment succeeded, the expected HTTPS index and package URLs
are reachable, and the signed feed matches the reviewed manifest. Verify
older Platform major paths remain available at their last compatible feed.
Deploy only the newest major's updates; do not overwrite older major entries.

For a stable full release, verify the user-facing [firmware installer](../user-guide/install.md)
can discover the published stable ZIP and checksum and the
[Compatibility Check guide](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/user-guide/kernel-compatibility.md)
can discover the complete stable Platform check. Testing installation is a
separately authorized printer qualification task.

## Resume interrupted preparation

Use the original request and saved artifacts wherever possible. GitHub's
**Re-run failed jobs** uses the original workflow revision and inputs. It
does not apply fixes that were merged afterward. If a workflow bug requires
a new trusted revision, promote the fix and resume through its supported
recovery inputs.

| Symptom | Action |
| --- | --- |
| Preparation fails or times out | Open the linked failed source run, correct the cause, and rerun failed jobs using the original inputs. Resume the original release orchestration run; it retains its selection and dispatch receipts. |
| A workflow dispatch reports 404 or an ambiguous response | Check whether GitHub accepted the target run; search for the exact recorded run ID or receipt. Do not dispatch a duplicate request blindly. |
| Preparation is green but nothing is published | Inspect its summary; the next stage may be dependency approval, an integration PR, a firmware-only proposal, or a legitimate no-op. |
| Dependencies are rejected | Follow [Correct a rejected dependency plan](#correct-a-rejected-dependency-plan). Do not approve incompatible rows to unblock release. |
| Component build or artifact expired | Restore the exact verified durable release/draft or original matching asset. If it cannot be verified, reprepare with reviewed inputs. Do not substitute the latest release or alter checksums. |
| Candidate PR has conflicts or failed checks | Preserve the exact source selection, resolve conflicts through a reviewed branch, and revalidate. Do not force-push protected branches. |
| Assembly fails | Inspect the integration commit and failed validation. Retry the original assembly when input bytes are unchanged. If firmware inputs change, verify a new assembly before promotion or publication. |
| Candidate-ready check prevents stable promotion | Verify the successful assembly corresponds to the selected candidate and acceptable promotion inputs. A changed runtime/build input requires reassembly. |
| Finalizer fails before a checkpoint is saved | Once its code and inputs are valid, run **03 Finalize approved release** on `main` with the original `request-id` and exact successful `assembly-run-id`. |
| Finalizer fails after a checkpoint is saved | Rerun failed jobs if the workflow revision is correct, or dispatch finalization with the original `request-id`. It restores the saved plan and assembly. |
| A draft was created but assets are missing | Verify its exact tag/source and asset state. Retry finalization; the publisher completes missing verified assets and refuses different bytes. Do not recreate or delete a correct partial draft. |
| A release or artifact is temporarily not visible | Wait for the bounded visibility checks. If the run still fails, confirm the exact object now exists and resume the saved request rather than rebuild. |
| Pages deployment fails | Check domain/HTTPS configuration, environment restrictions, and verified feed availability. Retry the appropriate Pages workflow; do not regenerate signed packages to fix deployment. |
| Version or signature mismatch | Stop. Check source identity, registry, package versions, and signing key fingerprint. Fix the underlying inputs; never replace an existing version with different bytes or bypass signature verification. |

The detailed [checkpoint and recovery contract](release-finalization.md#checkpoints-and-recovery)
explains which assembly and plan IDs are preserved. A failed finalizer does
not require deleting all releases or repeating dependency approval.

### Abandon a request safely

Only one coordinated request can be active. If recovery is impossible or the
selection must change, have the owner cancel its running jobs and close pending
integration or promotion PRs. Inspect its exact saved receipts, existing
drafts, and release state before retiring its owned
`repo/release-request-<run-id>` reference. This is an explicit cancellation,
not a normal retry step. Preserve valid drafts and existing published assets.
A completed or cancelled request must not reopen its integration proposal.

If the goal is a deliberately clean pre-production test, first back up the
approved registry and identify all test releases and tags to remove. The
owner must explicitly authorize destructive cleanup. Reset only test registry
entries through a reviewed PR, preserve the signing key and initial versions,
and promote the reset before bootstrapping the channel. Never reset a real
published feed or production release history as a routine troubleshooting step.

## Verify the pipeline after changes

Use [Validate coordinated releases](release-test-run.md) for the regression
matrix, local checks and evidence to capture when changing CI. Record run and
attempt IDs, exact source revisions, reviewed dependency digest, retained asset
checksums, release URLs and Pages results. Keep local software validation,
hosted CI results and separately authorized printer testing distinct.
