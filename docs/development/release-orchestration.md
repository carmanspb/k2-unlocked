# Release K2 Unlocked

Use this guide to release K2 Unlocked, Platform, or any combination of
application components. You can prepare a complete firmware release, update
one or more applications through the APK repository, or rebuild selected
components for troubleshooting.

This guide assumes release automation is already configured. For initial setup,
see [Set up the release pipeline](release-setup.md). For the meaning of every
workflow option, see [Release workflow inputs](release-workflow-options.md).

## Choose the release channel

| Setting | Alpha | Beta | Stable |
| --- | --- | --- | --- |
| Use changes merged into these branches in Platform and component repositories | `develop` | `develop` | `main` |
| Run the release orchestration workflow in K2 Unlocked from | `main` | `main` | `main` |
| Update this APK repository | `dev.k2unlocked.org/alpha` | `dev.k2unlocked.org/beta` | `k2unlocked.org/apk` |
| Example version | `1.2.0-alpha.1` | `1.2.0-beta.1` | `1.2.0` |
| GitHub release after finalization | Draft (current CI) | Draft (current CI) | Published after you merge the promotion PR |

**Current behavior:** alpha and beta GitHub Releases remain drafts. The
release team can access them, but public users cannot download them from
GitHub. Their APK repositories can be published for testing. Publishing alpha
and beta as public GitHub prereleases is not implemented by the current
finalization workflow.

The three APK repositories are separate. Each retains the package versions from
its own previous releases. The stable repository never includes alpha or beta
packages.

For stable, first merge the intended changes into `main` in Platform and the
selected component repositories. For alpha or beta, the changes only need to
be in `develop`. Before starting, confirm the intended changes have passed
CI and no other release request is active.

## Select a release

1. Open [01 Prepare selected release](https://github.com/carmanspb/k2-unlocked/actions/workflows/prepare-selected-release.yml)
   in the K2 Unlocked repository.
2. Select **Run workflow**.
3. In GitHub's **Use workflow from** dropdown, select **main**.
4. In the separate **Release channel** dropdown, select `alpha`, `beta`, or
   `stable`.

> [!IMPORTANT]
> Always select `main` in the first dropdown, including for alpha and beta.
> The channel determines which branches supply the component source code.
> Selecting `develop` under **Use workflow from** causes the release
> orchestration workflow to skip.

5. Enable the options that match what you want to release, using the table in
   the next section. Leave the other options off.
6. Select **Run workflow**.

### Selection examples

| What you want to release | Options to enable |
| --- | --- |
| Full firmware, including all components and Platform | **Full firmware**, **Release all components**, **Platform** |
| A single component, such as Fluidd | **Fluidd** |
| Several components, such as Fluidd and Config | **Fluidd**, **Config** |
| All application components, without a firmware ZIP | **Release all components** |
| Platform, including Compatibility Check | **Platform** |
| Fluidd and Config, including a full firmware ZIP | **Fluidd**, **Config**, **Full firmware** |
| Firmware only, using existing Platform and packages | **Full firmware** |
| A new Platform major with full firmware | **Platform**, **Release all components**, **Full firmware**; enter the owner-approved version in **Approved Platform major** |
| Rebuild all source components and Platform for troubleshooting | **Platform**, **Release all components**, **Force rebuild**; select **Full firmware** if you also need firmware |
| Rebuild a single application for troubleshooting | The relevant application, **Force rebuild** |

For the first release of an empty channel, select **Release all components**
and **Platform**. Select **Full firmware** if you also want the installable
firmware ZIP. After the first signed APK repository is ready, you can perform
partial releases for that channel.

**Release all components** does not include Platform. Select Platform
separately, and leave **Approved Platform major** empty unless you explicitly
want a new major version.

**Force rebuild** bypasses source build reuse for the selected projects. It
does not force a new version or prevent reuse of unchanged APKs. Use it to
diagnose a build problem; leave it off for normal releases. See
[all workflow options](release-workflow-options.md#01-prepare-selected-release)
for the complete list and defaults.

### What happens to versions and builds?

You do not need to increment versions manually. CI checks the changes since
the prior release and uses the conventional PR titles to calculate the version.
It builds changed payloads and reuses unchanged ones. Documentation and
administrative CI changes alone do not require an application release.

Platform Services versions each service separately. Platform includes the
kernel and Compatibility Check: checker changes require a Platform release,
and unchanged layers or checker assets can be reused. If nothing relevant
changed, the release request finishes without creating redundant releases.

See [versioning and build reuse](package-releases.md#versioning-and-build-reuse)
for the detailed rules.

## Release workflow at a glance

The same workflow applies to all release channels.

- **Blue border:** an action you perform.
- **Orange dashed border:** a step that differs by release channel.
- **Default border:** an automatic step.
- **Dotted arrow:** parallel activity; the pipeline does not wait for it.

```mermaid
flowchart LR
    A["K2 Unlocked → Actions (main)<br/>Run: 01 Prepare selected release"]
    B["Selected component repositories / Platform<br/>Build or reuse release assets<br/>Stable: main · Alpha / beta: develop"]
    V["Changed application repositories<br/>Automatically create draft releases with notes"]
    C["Component repositories → Releases<br/>You have time to review and edit draft release notes before merging"]
    D{"APK repository changes?"}
    E["Package Feed → Actions<br/>Automatically trigger: Prepare candidate APK feed"]
    F["Package Feed → same Actions run<br/>Manually approve dependencies to proceed"]
    G["Package Feed → same Actions run<br/>Build and sign APK repository"]
    P["K2 Unlocked → Pull requests<br/>Automatically open integration PR<br/>Update APK repository and release candidate"]
    H["K2 Unlocked → Pull requests<br/>Review and merge integration PR into develop"]
    I["K2 Unlocked → Actions<br/>Automatically starts on merge:<br/>02 Assemble selected firmware candidate"]
    J{"Channel?"}
    Q["K2 Unlocked → Pull requests<br/>Automatically open develop-to-main PR"]
    K["K2 Unlocked → Pull requests<br/>Review and merge promotion PR into main"]
    L["K2 Unlocked → Actions<br/>Automatically starts: 03 Finalize approved release<br/>Publish stable releases"]
    M["K2 Unlocked → Actions<br/>Automatically starts: 03 Finalize approved release<br/>Finalize alpha / beta drafts"]
    N["K2 Unlocked → Actions<br/>Manually run: 04 Deploy GitHub Pages<br/>Deploy stable APK repository"]
    O["Package Feed → Actions<br/>Manually run: 04 Deploy testing APK feeds<br/>Deploy alpha / beta APK repositories"]
    X["No release needed<br/>Workflow finishes"]

    A --> B --> V --> D
    V -.-> C -.-> H
    D -->|Yes| E --> F --> G --> P --> H
    D -->|Firmware only| P
    D -->|Nothing changed| X
    H --> I --> J
    J -->|Stable| Q --> K --> L --> N
    J -->|Alpha / beta| M --> O

    classDef manual stroke-width:3px,stroke:#2563eb
    classDef channel stroke-dasharray:5 3,stroke-width:2px,stroke:#d97706
    class A,C,F,H,K,N,O manual
    class B,J,L,M channel
```

After source preparation, changed application components automatically create
draft releases with assets and release notes. Review and edit these in each
component repository's **Releases** page while APK preparation continues.
This is a parallel activity, not an approval gate. Finish your edits before
reviewing and merging the integration PR into `develop`. Platform creates its
release later, during finalization. Dependency approval is separate: the dispatched workflow
in **Package Feed** pauses until you approve its dependency map.

For stable, assembly on `develop` is the validation step before you approve
the promotion to `main`. The finalizer publishes the verified release after
that merge, without rebuilding the firmware. For alpha and beta, finalization
starts after assembly without a main promotion. Deploy Pages manually only
when the signed APK repository changed.

## Step 1: Review release preparation

After starting **01 Prepare selected release**, open its run summary. Follow the
links to each selected component's preparation run.

Confirm that:

- Each changed component has the intended version and source branch.
- Unchanged components retain their existing versions.
- Selected builds and artifact verification have succeeded.
- If Platform was selected, its kernel, Compatibility Check and Platform
  versions are correct.

Changed application components create draft GitHub Releases during preparation.
Open **Releases** in each changed component repository and review the
description. Rearrange features, improvements and bug fixes, and add any
required upgrade instructions. Edit the description directly in GitHub.
Do not publish the draft yourself.

Review these notes while preparation and dependency planning continue. The
pipeline does not wait for release notes review; finish editing before merging
the integration PR.
See [Review release notes](release-notes.md) for examples. Platform's
release is created during finalization, not during preparation.

## Step 2: Review and approve APK dependencies

When the APK repository needs an update, the release orchestration workflow
automatically dispatches a separate workflow,
[Prepare candidate APK feed](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/prepare-release.yml)
in Package Feed. This workflow pauses before building APKs.

1. Open the linked Package Feed run and review its dependency map in the job
   summary.
2. Confirm the Platform version, package versions and package dependencies.
   Check that the selected provider versions satisfy consumer requirements.
   Mutually dependent packages, such as Config and Klipper, can be installed
   together; a circular dependency does not by itself indicate an error.
3. On the waiting run, select **Review deployments**, select
   `release-dependencies`, and approve the reviewed plan.

If something is incorrect, choose **Reject** instead. Do not approve a plan just
to unblock the release.

After approval, the workflow builds the affected APKs, retains unchanged
packages, verifies the APK repository and signs it. It then starts the
distribution integration automatically. If there are no changes to the APK
repository, this workflow and approval may be skipped.

### Correct a rejected dependency plan

Correct the dependency declaration or shared default dependencies in the
responsible repository. Merge the correction into the appropriate release
source branch. Abandon the rejected request safely, then start a new
release request. The prepared drafts and matching build caches can be reused.

Package Feed also provides `dependency-overrides-json` for a diagnostic run
with the same source assets. However, a manually dispatched run with changed
inputs cannot complete the automatic release handoff for the original
request. See
[Prepare candidate APK feed](release-workflow-options.md#prepare-candidate-apk-feed)
for the override format and limitations.

## Step 3: Merge the integration PR

The verified APK repository triggers an integration PR in K2 Unlocked.

1. Review the PR to `develop`.
2. Verify that it includes the intended Platform and component versions and
   changes only the correct APK repository. Other channels and older Platform
   major repositories must remain unchanged.
3. Wait for the required checks to pass.
4. Merge the PR into `develop`.

Do not manually edit the recorded versions, checksums or artifact IDs. If the
selected packages are wrong, correct the originating request instead.

## Step 4: Verify assembly

Merging the integration PR automatically starts
[02 Assemble selected firmware candidate](https://github.com/carmanspb/k2-unlocked/actions/workflows/assemble-candidate.yml).

Wait for this workflow to succeed.

- **Full firmware:** CI installs the selected APKs into the Platform image,
  validates the assembly and creates the firmware ZIP and checksum.
- **Component-only release:** CI validates the APK installation without
  creating or incrementing a firmware release.

The successful assembly is the release candidate. Record its workflow run
ID; you may need it if finalization fails.

## Step 5: Finalize the release

### Stable

After assembly succeeds, a promotion PR from `develop` to `main` is created
or reused.

1. Verify the candidate-readiness check passed.
2. Review the promotion PR and confirm the assembled release is correct.
3. Merge the promotion PR into `main`.

This merge is the owner's manual approval to publish. The
[03 Finalize approved release](https://github.com/carmanspb/k2-unlocked/actions/workflows/finalize-release.yml)
workflow publishes the selected stable releases automatically.

### Alpha or beta

After successful assembly, **03 Finalize approved release** starts
automatically. No `develop` → `main` promotion is required.

### Verify the results

Wait for finalization to finish successfully. Review the affected GitHub
Releases:

- Selected application releases contain the expected versions and assets.
- If selected, Platform includes the complete Compatibility Check assets.
- If full firmware was requested, K2 Unlocked contains the firmware ZIP and
  its checksum.
- If the APK repository changed, Package Feed contains the signed APK
  repository and its checksum.

K2 Unlocked's release description combines the reviewed component notes by
component. Check the final description and edit it if necessary. Edits made
to a component description after finalization do not automatically update
the distribution description.

For asset inventories and publication details, see
[Coordinated release finalization](release-finalization.md).

## Step 6: Deploy and verify the correct APK repository

If the APK repository changed, perform the manual deployment after
finalization succeeds.

| Release channel | Repository | Run this workflow |
| --- | --- | --- |
| Stable | K2 Unlocked | [04 Deploy GitHub Pages](https://github.com/carmanspb/k2-unlocked/actions/workflows/pages.yml) |
| Alpha or beta | Package Feed | [04 Deploy testing APK feeds](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/development-pages.yml) |

Select `main` in the GitHub branch dropdown for either workflow. Neither
workflow has additional inputs.

After deployment, confirm that the index and packages are available at the
expected address. For Platform major 1, the index paths are:

| Channel | Example APK repository index |
| --- | --- |
| Stable | `https://k2unlocked.org/apk/v1/armv7/Packages.adb` |
| Alpha | `https://dev.k2unlocked.org/alpha/v1/armv7/Packages.adb` |
| Beta | `https://dev.k2unlocked.org/beta/v1/armv7/Packages.adb` |

Substitute the actual Platform major in the address. Verify the deployment
workflow's signature checks and confirm older Platform major repositories
remain available. Testing deployment updates both populated testing channels;
it does not change the stable site.

For stable full firmware, also confirm that the
[firmware installation guide](../user-guide/install.md) and
[Compatibility Check guide](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/user-guide/kernel-compatibility.md)
locate the expected published assets. A release pipeline test does not qualify
a live printer installation.

## Troubleshoot a release

Do not delete releases or rebuild the entire system to retry a failed job.
Open the failed run and identify its failed step first.

| Problem | What to do |
| --- | --- |
| 01 Prepare selected release is skipped | Start it from `main`, then select the required channel. |
| 01 succeeds but nothing is released | Follow its run summary to dependency approval or the integration PR. If nothing changed, no release is required. |
| A component build fails | Fix its cause and retry the failed preparation. The remaining verified sources can be reused. |
| A dependency plan is wrong | Reject it and follow [Correct a rejected dependency plan](#correct-a-rejected-dependency-plan). |
| GitHub reports a missing workflow run or artifact | Check whether the exact run or artifact has appeared. Avoid dispatching a duplicate workflow. |
| Integration PR checks fail | Resolve the issue in a reviewed branch and revalidate. |
| Firmware assembly fails | Inspect the failed validation. Retry the original assembly if the inputs are unchanged. Reassemble when the inputs change. |
| Stable promotion is blocked | Check the candidate-readiness status and successful assembly. Verify the promotion includes the same approved candidate. |
| Finalization fails | Use the recovery instructions after this table. |
| A draft exists without all assets | Retry finalization after confirming the draft belongs to the intended version and source. Do not delete or recreate it. |
| APK deployment fails | Fix the Pages configuration or retry deployment of the verified signed repository. Do not rebuild the packages. |
| Source, asset or signature mismatch | Stop and correct the underlying selection. Never overwrite the released version or bypass the verification. |

### Retry finalization

First try **Re-run failed jobs** if the failure is transient and the original
workflow code is correct. GitHub reruns the original workflow revision; a fix
merged since the failure will not be included.

If finalization requires new workflow code, merge and promote the fix, then
run **03 Finalize approved release** from `main`:

- **Request ID:** the ID of the original **01 Prepare selected release** run.
- **Assembly run ID:** the ID of the successful **02 Assemble selected
  firmware candidate** run. Required when finalization did not save its
  checkpoint yet; otherwise leave empty.

This resumes the existing release rather than preparing components and
dependencies again. For the underlying recovery contract, see
[Coordinated release finalization](release-finalization.md#checkpoints-and-recovery).

### Abandon a request

Only one release request can be active at a time. If you must change its
selection, have the owner cancel its running workflows and close outstanding
integration or promotion PRs. Review the saved artifacts and drafts before
retiring the exact active request reference. Keep valid drafts and published
assets. See [release request recovery](release-finalization.md#checkpoints-and-recovery)
for the implementation details.

Clearing releases, tags or APK repository entries is reserved for deliberately
resetting a pre-production test with owner approval. It is not a normal
release or troubleshooting step.

## Test changes to the release pipeline

Use [Validate coordinated releases](release-test-run.md) when making CI
changes or testing specific release cases. It lists the full and partial
release scenarios, no-change and reuse checks, and evidence to capture.
