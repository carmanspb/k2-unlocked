# Release K2 Unlocked

Use this guide to release K2 Unlocked, Platform, or any combination of
application components. You can prepare a complete firmware release, update
one or more applications through the APK repository, or rebuild selected
components for troubleshooting.

This guide assumes release automation is already configured. For initial setup,
see [Set up the release pipeline](setup/release-setup.md). For the meaning of every
workflow option, see [Release workflow inputs](workflow-options.md).

## Choose the release channel

| Setting | Alpha | Beta | Stable |
| --- | --- | --- | --- |
| Use changes merged into these branches in Platform and component repositories | `develop` | `develop` | `main` |
| Run the release orchestration workflow in K2 Unlocked from | `main` | `main` | `main` |
| Update this APK repository | `dev.k2unlocked.org/alpha` | `dev.k2unlocked.org/beta` | `k2unlocked.org/apk` |
| Example version | `1.2.0-alpha.1` | `1.2.0-beta.1` | `1.2.0` |
| Full firmware GitHub release after approval | Public prerelease | Public prerelease | Draft after promotion; you publish in GitHub |

An unchanged alpha, beta and stable promotion share one numeric version.
The latest reachable release in the same component family supplies the
baseline. A payload fix, performance change or build change increments the
patch. A feature increments the minor version. A breaking change increments
the major version. New numeric versions start their own channel counters.

An application major update counts as a firmware minor update. A Platform
major update, a package removal or an explicitly breaking distribution
change still increments the firmware major. Existing release tags stay intact.

For alpha and beta, approved full K2 Unlocked firmware is prepared as a
GitHub prerelease draft. Component, Platform and Package Feed preparation
releases remain drafts. Package-only releases do not create a firmware
release. Edit and publish the prerelease draft, then deploy testing Pages
manually. For stable full firmware, review and publish the draft in
GitHub before deploying production Pages manually.

The three APK repositories are separate. Each retains the package versions from
its own previous releases. The stable repository never includes alpha or beta
packages.

For stable, first merge the intended changes into `main` in Platform and the
selected component repositories. For alpha or beta, the changes only need to
be in `develop`. Before starting, confirm the intended changes have passed
CI and no other release request is active.

## Check release inputs

Before dispatching builds, the coordinator checks access to the selected
branches and preparation workflows, checks stable promotion history and
looks for duplicate releases. It also checks merged runtime dependencies.
A direct change on `main`, even a README edit, can break the promotion
proof. Bring the change into `develop` and use a normal two-parent promotion.

The coordinator sees only releases visible to its read token. Each component
uses its own draft access to check the exact calculated version before
building. A matching stable draft keeps its verified files and edited notes,
even with **Force rebuild**. A conflicting source or checksum stops recovery.
Do not delete drafts to retry a run. Check the reported run links for other
failed and pending preparations before retiring a request.

## Review the assembly report

Open **Report selected build inputs** in the assembly run or download
`release-provenance-<attempt>`. Match the source commit, workflow commit,
run attempt, artifact ID and SHA-256 against the selected candidate.
The report distinguishes build steps from verified reuse. Unknown means
the run did not provide enough evidence. Check that run before approval.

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
| Full firmware, including all components and Platform | **Full firmware**, **Platform** |
| A single component, such as Fluidd | **Fluidd** |
| Several components, such as Fluidd and Config | **Fluidd**, **Config** |
| All application components, without a firmware ZIP | **Release all components** |
| Platform, including Compatibility Check | **Platform** |
| Fluidd and Config, including a full firmware ZIP | **Fluidd**, **Config**, **Full firmware** |
| Full firmware using the existing Platform and checking all components | **Full firmware** |
| A new Platform major with full firmware | **Platform**, **Full firmware**; enter the owner-approved version in **Approved Platform major** |
| Rebuild all source components and Platform for troubleshooting | **Platform**, **Release all components**, **Force rebuild**; select **Full firmware** if you also need firmware |
| Rebuild a single application for troubleshooting | The relevant application, **Force rebuild** |

For the first release of an empty channel, select **Release all components**
and **Platform**. Select **Full firmware** if you also want the installable
firmware ZIP. After the first signed APK repository is ready, you can perform
partial releases for that channel.

**Full firmware** checks all application components when no individual component is selected. Select individual components to limit preparation to those components. **Release all components** overrides individual selections. Neither option selects Platform. Select Platform
separately, and leave **Approved Platform major** empty unless you explicitly
want a new major version.

**Force rebuild** rebuilds eligible inputs. It does not allocate a new
version or prevent reuse of unchanged APKs. Leave it off for normal releases. See
[all workflow options](workflow-options.md#01-prepare-selected-release)
for the complete list and defaults.

### What happens to versions and builds?

You do not need to increment versions manually. CI checks the changes since
the prior release and uses the conventional PR titles to calculate the version.
It builds changed payloads and reuses unchanged ones. Documentation and
administrative CI changes alone do not require an application release.

Platform Services versions each service separately. Platform supplies the
released kernel for the independent Compatibility Check. For checker-only
changes, run **Release Compatibility Check** in the Platform repository. If nothing relevant
changed, the release request finishes without creating redundant releases.

See [versioning and build reuse](package-releases.md#versioning-and-build-reuse)
for the detailed rules.

## Release workflow at a glance

The same workflow applies to all release channels. Stable uses `main` in the
selected component and Platform repositories; alpha and beta use `develop`.

- **Blue border:** an action you perform.
- **Default border:** an automatic step.
- **Dotted arrow:** parallel activity; the pipeline does not wait for it.

```mermaid
flowchart LR
    A["Run “01 Prepare selected release” in K2 Unlocked GH Actions"]
    B["Selected changed components are built. Release assets are reused for components without changes"]
    V["Draft releases are automatically created in component repositories when needed"]
    C["You have time to review and edit draft release notes across released components"]
    D{"APK repository changes?"}
    E["“Prepare candidate APK feed” GH Action is automatically triggered in Package Feed"]
    F["You have to manually review and approve or reject APK dependencies in “Prepare candidate APK feed”"]
    G["APK repository is built and signed in Package Feed"]
    P["Integration PR opens automatically in K2 Unlocked"]
    H["Review and merge integration PR into develop branch of K2 Unlocked"]
    I["“02 Assemble selected firmware candidate” automatically starts in K2 Unlocked GH Actions"]
    J{"Channel?"}
    Q["Promotion PR opens automatically in K2 Unlocked"]
    K["Review and merge promotion PR into main<br/>K2 Unlocked"]
    L["“03 Finalize approved release” publishes stable providers and Feed; creates full firmware draft if selected"]
    R["Review and publish stable firmware draft in GitHub (if selected)"]
    M["“03 Finalize approved release” starts automatically in K2 Unlocked GH Actions and finalizes alpha / beta and prepares approved full firmware as a prerelease draft"]
    N["Manually run “04 Deploy GitHub Pages” GH Action in K2 Unlocked"]
    O["Review, edit and publish prerelease draft, then manually run “04 Deploy testing APK feeds” in Package Feed"]
    X["No release needed<br/>Workflow finishes"]

    A --> B --> V --> D
    V -.-> C -.-> H
    D -->|Yes| E --> F --> G --> P --> H
    D -->|Firmware only| P
    D -->|Nothing changed| X
    H --> I --> J
    J -->|Stable| Q --> K --> L --> R --> N
    J -->|Alpha / beta| M
    M -->|Testing APKs or firmware changed| O

    classDef manual stroke-width:3px,stroke:#2563eb
    class A,C,F,H,K,R,N manual
```

## Step 1: Review and edit component draft release notes

After you run **01 Prepare selected release** in K2 Unlocked GitHub Actions,
the selected components and Platform build or reuse their release assets.

1. Open the workflow run summary in K2 Unlocked.
2. Follow the links to the selected component repositories' GitHub Actions
   runs. Verify that the expected versions have been selected and the builds
   have succeeded. Unchanged components retain their existing versions.
3. Open **Releases** in each changed component repository. Draft releases
   are automatically created when needed.
4. Review and edit the draft release notes. Verify features, improvements,
   bug fixes and any required upgrade instructions.

You have time to review draft release notes across the released components
while the APK repository is being prepared. The pipeline does not pause
for this review. Finish your edits **before reviewing and merging the
integration PR into `develop` in K2 Unlocked**.

If Platform was selected, verify its Platform, kernel and Compatibility
Check versions in its preparation run. Its draft release is created later,
during finalization.

Keep the shared release note categories. Remove empty categories and internal CI
changes as needed. Add required migration instructions for breaking changes;
do not claim unverified compatibility or performance results.

## Step 2: Review and approve APK dependencies

If the APK repository needs an update, K2 Unlocked automatically triggers
[Prepare candidate APK feed](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/prepare-release.yml)
in Package Feed GitHub Actions.

1. Open the linked **Prepare candidate APK feed** run in Package Feed.
2. Review the dependency map displayed in the workflow summary. Verify the
   Platform version, package versions, and dependencies. Make sure the
   selected versions provide the required functionality.
3. In the same workflow run, select **Review deployments** and
   `release-dependencies`.
4. Approve the dependencies to proceed, or select **Reject** if a correction
   is needed.

This is a required manual approval. The APK build does not start until you
approve the dependency map. Packages with mutual dependencies, such as
Config and Klipper, can be installed together; that is not an error.

After approval, Package Feed automatically builds and signs the APK
repository. It reuses unchanged APKs and verifies the completed repository.

If the APK repository has no changes but firmware needs assembly, the
pipeline skips dependency review and reuses the existing signed APK repository.
If nothing needs updating, the workflow finishes without creating a release.

### Correct a rejected dependency plan

If a dependency is incorrect, reject the approval. Correct the dependency
in the responsible component repository or in Package Feed's shared default
dependencies. Merge the correction into the appropriate source branch.

Abandon the rejected release request safely and run **01 Prepare selected
release** again. Valid draft assets and matching build caches can be reused.

Package Feed also has a diagnostic `dependency-overrides-json` option in
**Prepare candidate APK feed**. It allows you to check a revised dependency
map without rebuilding the component payloads. However, a manually started
Feed run with altered inputs cannot automatically continue the original
release request. See
[Prepare candidate APK feed](workflow-options.md#prepare-candidate-apk-feed)
for the override format and limitation.

## Step 3: Review and merge the integration PR into develop

After Package Feed builds and verifies the signed APK repository, an
integration PR opens automatically in K2 Unlocked. For example,
`chore: integrate alpha release candidate`.

1. Open **Pull requests** in K2 Unlocked and select the integration PR.
2. Confirm the target branch is `develop`.
3. Confirm the selected Platform and component versions are correct, and the
   PR updates only the intended APK repository. Older Platform major
   repositories and other channels must remain unchanged.
4. Confirm you have finished reviewing and editing component release notes.
5. Wait for the required checks to pass, then merge the PR into `develop`.

Do not manually edit recorded versions, checksums or artifact IDs in the PR.
If the selected packages are wrong, correct the release request.

## Step 4: Verify assembly

Merging the integration PR into `develop` automatically starts
[02 Assemble selected firmware candidate](https://github.com/carmanspb/k2-unlocked/actions/workflows/assemble-candidate.yml)
in K2 Unlocked GitHub Actions.

Open the workflow run and wait for it to succeed:

- **Full firmware:** CI installs the approved APKs into the Platform image,
  verifies the assembled firmware, and creates the firmware ZIP, checksum and
  `updater.cpio.gz` using the [verified selected Platform updater source](../../.github/actions/assemble-firmware/action.yml).
  The ZIP records the assembled Alpine release for signed update checks.
- **Component-only release:** CI verifies the APK installation without
  creating a firmware ZIP or changing the K2 Unlocked firmware version.

Record the successful assembly run ID. You may need it if **03 Finalize
approved release** fails.

## Step 5: Finalize the release

### Stable

After successful assembly, a promotion PR opens automatically in K2 Unlocked,
unless a suitable promotion PR is already open.

1. Open **Pull requests** in K2 Unlocked and select the promotion PR.
2. Confirm the target branch is `main` and the source branch is `develop`.
3. Verify the assembly and the candidate-readiness check have passed.
4. Review and merge the promotion PR into `main`.

The merge is your manual approval of the stable release.
[03 Finalize approved release](https://github.com/carmanspb/k2-unlocked/actions/workflows/finalize-release.yml)
then publishes approved stable component, Platform, checker and Feed
releases as selected. For full firmware, it creates a GitHub draft with
verified assets and combined release notes. It does not publish that draft.

### Alpha or beta

After successful assembly, **03 Finalize approved release** starts
automatically in K2 Unlocked GitHub Actions. You do not need to merge
`develop` into `main`. Review and merge the integration PR as the approval
for the selected alpha or beta release. Finalization keeps component and
Feed releases as drafts and prepares approved full firmware as a verified
GitHub prerelease draft.

### Verify the completed releases

Wait for **03 Finalize approved release** to finish successfully. Open
**Releases** in the repositories affected by your selection and verify:

- Each released component has its expected version, assets and release notes.
- If Platform was released, its Compatibility Check assets are included.
- If full firmware was selected, K2 Unlocked has the firmware ZIP,
  checksum and `updater.cpio.gz`.
- If the APK repository changed, Package Feed has the signed APK repository
  archive and checksum.

K2 Unlocked's release description includes the reviewed release notes
organized by component. Review the final description and edit it if needed.
The touchscreen displays introductory Markdown (including level-one `#`
headings) in order and opens each level-two `##` heading as a separate section.
Keep component headings at level two and any introductory prose before them.
Subsequent edits to an individual component's release notes do not
automatically update the K2 Unlocked description.

For full firmware on any channel, open the [K2 Unlocked releases](https://github.com/carmanspb/k2-unlocked/releases),
review and edit the draft notes, and select **Publish release** in GitHub.
Keep stable as a regular release; mark alpha and beta as prereleases. No
additional workflow is required to publish the draft.

For the exact filenames attached to each release, see
[Release assets](release-finalization.md#release-assets).

## Step 6: Deploy and verify updates

After successful alpha or beta distribution preparation, review, edit and
publish the prerelease draft in GitHub. Then manually run **04 Deploy testing APK feeds**
from Package Feed's `main` branch. Publish the stable firmware draft first if
full stable firmware was selected, then run production Pages manually. Each
site publishes its own channel metadata and APK repository using the current
GitHub release notes.

If a Discord webhook is configured for the site's `github-pages` environment,
a successful deployment announces newly changed firmware or package releases.
Refreshing only the website or release notes does not send a release
announcement. See [Configure GitHub Pages](setup/release-setup.md#6-configure-github-pages).

| What changed | Workflow |
| --- | --- |
| Stable APKs, published stable firmware, or their release notes | K2 Unlocked · [04 Deploy GitHub Pages](https://github.com/carmanspb/k2-unlocked/actions/workflows/pages.yml) |
| Alpha or beta APKs, published testing firmware, or their release notes | Package Feed · [04 Deploy testing APK feeds](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/development-pages.yml) |

### Firmware metadata

Verify that approved alpha and beta full firmware is a public GitHub
prerelease before deploying the testing site. Keep stable releases marked as
regular releases. Drafts never replace a published firmware offer.

The [main workflow](../../.github/workflows/pages.yml) stages stable APKs
and stable firmware metadata. The testing workflow stages alpha and beta
APKs and firmware metadata together with the reviewed development website.
Both use the same [firmware signer](../../packaging/firmware_pages.py)
from reviewed distribution tooling on `main`. The signer verifies the ZIP
and updater against GitHub asset digests, includes the distribution release
description up to 40,000 bytes, and signs the metadata automatically. No
separate metadata upload is needed.

| Channel | Firmware metadata URL |
| --- | --- |
| Stable | `https://k2unlocked.org/firmware/latest.json` |
| Beta | `https://dev.k2unlocked.org/firmware/beta/latest.json` |
| Alpha | `https://dev.k2unlocked.org/firmware/alpha/latest.json` |

For each populated channel, check the version and compare `firmware_sha256`
with the ZIP digest and `installer_sha256` with the `updater.cpio.gz` digest.
To verify the beta signature, run these commands in a temporary directory
containing a copy of the repository's public key from `config/k2-unlocked.rsa.pub`.

```sh
url=https://dev.k2unlocked.org/firmware/beta/latest.json
curl -fsS "$url" -o latest.json &&
curl -fsS "$url.sig" -o latest.json.sig &&
openssl dgst -sha256 -verify k2-unlocked.rsa.pub -signature latest.json.sig latest.json
```

Expect `Verified OK`. A valid release may still be absent from the touchscreen
if the [upgrade criteria](../development/firmware-upgrades.md#how-an-upgrade-reaches-the-printer)
are unmet.

### Package feeds and notes

Both deployments collect current component release descriptions for the
exact versions in the staged feeds before uploading the site. Testing can
read drafts. Stable uses published releases. Check `release-notes.json`
beside each `Packages.adb`. Packages with the same source repository and
release tag share one description. To correct notes, edit the corresponding
GitHub release and rerun Pages. The signed APK bundle stays unchanged.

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
[firmware installation guide](https://k2unlocked.org/install.html) ([Markdown](../../site/content/get-k2-unlocked/02-install.md)) and
[Compatibility Check guide](https://k2unlocked.org/kernel-compatibility.html) ([Markdown](../../site/content/get-k2-unlocked/01-kernel-compatibility.md))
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

### Replace a withdrawn stable release

Keep the previous tags and release receipts. A stable firmware release
returned to draft still counts toward version history when GitHub records
a previous publication and the tag matches the recorded source. An unpublished draft alone
does not establish that history.

For a replacement root filesystem, prepare a new Platform version. The
coordinator compares the selected root filesystem checksum with the signed
feed before requesting dependency approval. A version already listed there
must retain its original bytes, even when the release is now a draft.

If a failed request already selected the old build, follow
[Abandon a request](#abandon-a-request) and start a new request after the
changes reach the release branches. Retrying the old request preserves its
original inputs.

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
[Release finalization and recovery](release-finalization.md#checkpoints-and-recovery).

### Abandon a request

Only one release request can be active at a time. If a workflow failed and
you can keep the same source commits and release options, rerun the failed jobs
in that request. Start a fresh request when you need different options or newer
source commits.

1. Cancel any running component or Package Feed jobs linked from the original
   request. Wait for the coordinator and its component runs to finish.
2. In K2 Unlocked Actions, run **Retire a failed release request** from
   `main`. Enter the run ID from the original **01 Prepare selected release**
   URL.
3. After the retirement workflow succeeds, run **01 Prepare selected release**
   again. It checks new PR dependencies against the selected source branches
   before starting any component builds.

If retirement reports a missing receipt or a firmware integration already in
progress, review the linked runs, integration PR, and saved artifacts before
retiring the exact request reference manually. Keep valid drafts and published
assets. See [Release finalization and recovery](release-finalization.md#checkpoints-and-recovery).

Clearing releases, tags or APK repository entries is reserved for deliberately
resetting a pre-production test with owner approval. It is not a normal
release or troubleshooting step.

## Test changes to the release pipeline

Use [Test the release pipeline](setup/release-test-run.md) when making CI
changes or testing specific release cases. It lists the full and partial
release scenarios, no-change and reuse checks, and evidence to capture.
