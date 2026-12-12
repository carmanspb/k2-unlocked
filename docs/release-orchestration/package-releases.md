# Package releases and APK packaging

This reference describes versioning, build reuse, and APK packaging rules
for developers. To release a component or a full firmware package, follow
[Release K2 Unlocked](release.md). Component preparation
workflows are for source preparation or troubleshooting.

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

Initial version variables are configured once during
[release pipeline setup](setup/release-setup.md#5-set-initial-versions).
Use the configured initial version only for the first release. Component
versioning calculates the highest change since the first alpha or beta before
the first stable release, and from the latest stable source afterward. Alpha
and beta have independent counters for each numeric version.

For example, an initial `0.1.0-alpha.1` becomes `0.1.1-alpha.1` after a
fix, then `0.2.0-alpha.1` after a feature. Another feature or fix within
that same prerelease cycle advances the counter rather than incrementing
the numeric version again. The first stable release is `0.2.0` if no
higher change occurs.

For full firmware, compare the selected Platform and package versions with the
latest complete firmware release in the current source history, regardless of
channel. The K2 Unlocked source version calculation also sets a minimum for
the result. A new component feature after `0.2.0-alpha.2` can produce
`0.3.0-beta.1`. Promoting the same versions can produce `0.2.0-beta.1`.
A component-only APK repository update leaves the firmware version unchanged.

Forks use the configured K2 tag prefix where applicable and retain upstream
tags independently.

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

Run **01 Prepare selected release** in K2 Unlocked GitHub Actions as described
in the [main release guide](release.md). The workflow selects
the versions, builds or reuses release assets, and collects package dependency
declarations. Changed application components automatically create draft
releases with release notes. Platform creates its release during finalization.

Review and edit component draft notes before reviewing and merging the
integration PR into K2 Unlocked `develop`. Preparation does not publish stable
releases or create their tags. Unchanged components retain their existing
versions and assets.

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

The first APK repository using these manifests must include the scoped application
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

The release orchestration workflow collects these declarations without
requiring separate component metadata PRs.

## Review dependencies and generate the APK repository

Package Feed owns package layouts, default runtime dependencies, signing,
repository indexes and packaging revisions. Component repositories own their
runtime archives and cross-component dependency declarations.

K2 Unlocked automatically starts **Prepare candidate APK feed** in Package
Feed GitHub Actions when the APK repository changes. Review and approve or
reject dependencies in that run. Only after approval does Package Feed build,
sign and verify the APK repository. Unchanged packages can be reused, and
packaging-only revisions can advance without changing component versions.

For the manual steps and correction procedure, see
[Review and approve APK dependencies](release.md#step-2-review-and-approve-apk-dependencies).
For the dependency and source selection schemas, see Package Feed's
[dependency review](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/docs/apk-packaging/dependency-review.md)
and [candidate APK preparation](https://github.com/carmanspb/k2-unlocked-package-feed/blob/main/docs/apk-packaging/approved-candidate-feed.md).

## Assemble and finalize

After APK preparation, an integration PR opens automatically in K2 Unlocked.
Follow [Release K2 Unlocked](release.md) to review and merge
the PR into `develop`, verify assembly, finalize the release, and manually
deploy the correct APK repository. For stable releases, the owner approves
a separate promotion to `main` before publication. Alpha and beta do not
require that promotion.

Keep older Platform major APK repositories available at their last compatible
version. Do not replace published APK versions, commit private signing keys,
or package active printer settings and calibration. APKs use transaction-end
OpenRC restart triggers for running services, not boot-time one-shot services.
Validate firmware against the [OTA preparation rules](../development/ota-package-preparation.md).
Keep printer qualification separate from build and APK installation checks.
