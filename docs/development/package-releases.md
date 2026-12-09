# K2 Unlocked release pipeline

This guide describes release preparation across K2 Unlocked, Platform,
Platform Services, applications, and Package Feed. Use the
[release orchestration workflow](release-orchestration.md) for both individual
and combined releases. Component preparation workflows are for source
preparation or troubleshooting.

**Rollout status:** the coordinated firmware workflow and component
migrations are deployed separately. Use only the preparation and finalization
workflows available on each repository's trusted release branches.

## Release channels

| Channel | Component source | GitHub release | Distribution |
| --- | --- | --- | --- |
| Alpha | `develop` | Draft, numbered `alpha.1`, `alpha.2`, and so on | Assemble on `develop` |
| Beta | `develop` | Draft, numbered `beta.1`, `beta.2`, and so on | Assemble on `develop` |
| Stable | Promoted `main` source | Published after successful finalization | Promote the reviewed assembly to `main` |

Use merge commits for `develop` to `main` promotions so source history remains
verifiable. Protect both branches against direct pushes, force pushes and
deletion. Use pull requests for changes. The owner may bypass checks through a
pull request when necessary, but not through a direct push.

## Versioning and build reuse

Conventional Commit headers determine the semantic version and release notes.
Use the same header in the PR title and merged commit.

| Header | Version effect for changed release inputs | Release notes |
| --- | --- | --- |
| `feat:` | Minor | New Features |
| `fix:` | Patch | Bug Fixes |
| `perf:` | Patch | Improvements |
| `!` in the header or `BREAKING CHANGE:` footer | Major | Breaking Changes |

Internal CI, documentation, and test changes do not enter the release notes.
Build-recipe changes that affect shipped outputs may still require a patch.
Historical PR titles without a conventional prefix appear under New Features. Documentation, administrative CI and test-only changes never allocate a component release.
Labels are not required for versioning, notes or build selection. Notes cover
changes since the previous published stable release, including for alpha and
beta candidates. The owner explicitly selects a new Platform major version.

Set the initial version once in each component repository. Where required,
use `K2_INITIAL_VERSION`; Platform uses `K2_INITIAL_PLATFORM_VERSION`, `K2_INITIAL_KERNEL_VERSION`, and `K2_INITIAL_COMPATIBILITY_VERSION`. Platform Services also supports the independent
`K2_INITIAL_SERVICE_VERSIONS` map. Forks use the configured K2 tag prefix where
applicable and retain upstream tags independently.

CI checks relevant changed paths, not PR titles. Reuse verified unchanged
release payloads rather than rebuilding them. Caches speed up builds when
a rebuild is necessary; draft and published release assets provide durable
storage. Platform Services versions each service independently. A release
includes the full service collection, even if only one service changed.

Platform owns the kernel and base filesystem. Its compatibility check depends
on the kernel and the compatibility-check inputs. A Platform-only change can
reuse an unchanged compatibility check, and component-only releases reuse the
existing Platform artifacts. See the
[Platform repository](https://github.com/carmanspb/k2-unlocked-platform) for
Platform-specific build information.

## Prepare release assets

1. Use the [release orchestration workflow](release-orchestration.md) for individual
   or combined releases. Run **01 Prepare release assets** in a component
   repository only for source preparation or diagnostics.
2. The preparation workflow determines which releases are required, calculates
   versions, collects dependency declarations, generates categorized notes
   and builds or restores verified assets. Leave force rebuild disabled for
   routine preparation.
3. Verify the resulting workflow summary and candidate assets. Changed application components create durable reviewable drafts. Platform preparation
   attaches verified assets without creating its release. Review component draft descriptions
   before dependency approval.
   Preparation does not create Git tags or publish stable releases.

Retain unchanged components at their existing versions. The release orchestration workflow
references their verified release assets alongside newly prepared assets.

## Application configuration lifecycle

Each application APK owns its packaged defaults under
`/etc/k2-unlocked/defaults/<application>/`. The Config APK owns only printer
profiles and shared printer macros under `defaults/klipper/`. Package Feed
generates a manifest under `defaults/manifests/` for each package with
persistent settings. Both printer models and both Cartographer profiles are
packaged; the manifest selects the appropriate profiles and copies the shared
files, including Cartographer macros, under their original names.

On firmware boot, `k2-data-layout` prepares persistent directories and
`k2-application-settings` provisions each scope using the detected model.
The settings service restores deleted files and tracks default content hashes
on UDISK. It preserves unchanged active files and local printer overrides.

During an APK update, the package's transaction-end trigger calls
`k2-application-settings -scope <scope>` when it owns persistent settings.
The service backs up the affected scope and applies changed defaults. If
provisioning fails, the trigger fails without restarting daemons. On success,
the trigger restarts only affected running OpenRC services and propagates
restart failures. Neither the settings service nor K2 System owns the
package restart operation.

The first feed using these manifests must include the scoped application
settings and data layout versions from Platform Services. Existing APK-owned
default paths remain unchanged.

## Declare package dependencies

Use `Requires:` in a merged PR description for runtime/version compatibility
between installable packages, for example:

```text
Requires: k2-unlocked-touchscreen -> k2-unlocked-platform-services/k2-system#456
```

Name the affected service on either side of a Platform Services dependency.
The aggregate repository is not an installable service package. Package Feed's
collector rescans the declarations before the consolidated dependency review.

Record shared Actions, workflow rollout, and repository setup as ordinary
`Deployment prerequisite:` links. They must not become runtime APK requirements;
Package Feed itself is build infrastructure rather than an installable provider.

Use [Prepare a coordinated release](release-orchestration.md) for centralized preparation without per-component metadata PRs.

## Review dependencies and generate the APK feed

Package Feed owns package layouts, default runtime dependencies, signing,
repository indexes and packaging revisions. Component repositories own their
runtime archives and cross-component compatibility declarations.

1. Run **Prepare candidate APK feed** or let the release orchestration workflow dispatch it with
   the selected component and Platform assets.
2. **Manual approval:** review the complete resolved dependency map in the
   workflow summary. Mutually dependent packages, such as Config and Klipper,
   are grouped and validated together. If a dependency needs correction,
   reject the plan and follow [Correct a rejected dependency plan](release-orchestration.md#correct-a-rejected-dependency-plan).
   The standalone override input can validate a revised plan, but automatic
   coordinated handoff requires the original dispatch receipt.
3. After approval, Package Feed generates or reuses the APKs, signs the feed
   and verifies fresh installation and supported upgrades. Packaging-only
   revisions can advance without changing the component version.
4. The signed feed is handed off to K2 Unlocked for a reviewed PR to `develop`.

See Package Feed's [dependency review](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/docs/dependency-review.md)
and [candidate feed preparation](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/docs/approved-candidate-feed.md)
for input schemas, setup and recovery procedures.

## Assemble and finalize

For component-only releases and full firmware releases, merge the reviewed
APK feed integration into `develop`. A component-only release need not
rebuild Platform or unrelated applications. A full firmware release also
assembles the selected Platform and installs the exact approved APK set in the
staged root filesystem.

- **Alpha and beta:** assemble and verify on `develop`; keep the component and
  distribution releases as drafts. Do not promote the feed to stable Pages.
- **Stable:** the owner reviews and merges the `develop` to `main` promotion.
  Finalization verifies the approved assembly, creates the applicable tags and
  publishes changed stable component releases and the distribution release.
  Unchanged releases keep their existing versions and assets.

**Manual publication:** run **04 Deploy GitHub Pages** on distribution `main`
for stable, or **04 Deploy testing APK feeds** on Package Feed `main` for alpha
and beta. See [deploy and verify the correct feed](release-orchestration.md#step-6-deploy-and-verify-the-correct-apk-repository). Update only the newest Platform major channel; keep the older
major feeds available without adding new component versions to them.

Do not replace published APK versions, commit private signing keys, or package
active printer settings and calibration. The feed uses transaction-end OpenRC
restart triggers for running services, not boot-time one-shot services.
Validate firmware against the [OTA preparation rules](ota-package-preparation.md).
Keep printer qualification separate from build and APK installation checks.
