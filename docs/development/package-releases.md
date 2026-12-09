# Package releases

**Status: Target architecture.** This specification defines the intended
release process. Existing build commands remain authoritative until migrated.

## Component packaging

Each component repository builds its ordinary runtime archive, including
owned application defaults and OpenRC definitions. Package Feed owns the APK
installation layout, default dependencies, signing and repository indexes.

| Requirement | Rule |
| --- | --- |
| Name and version | Use the component release version; increment the APK revision for packaging-only changes. |
| Architecture | Use noarch for architecture-independent assets and ARMv7 for native code. |
| Dependencies | Keep unconditional dependencies in Package Feed; collect cross-project PR requirements in release metadata. |
| Configuration | Keep active printer settings, calibration and secrets outside packages. |
| Hooks | Package Feed generates transaction-end triggers for scoped configuration provisioning and affected OpenRC daemons. Boot-time one-shot services are not restarted by these triggers. |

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

Use [Prepare a coordinated release](release-orchestration.md) for centralized
preparation without per-component metadata PRs. The following metadata/publication
procedures describe the legacy flow retained during rollout.

## Legacy component release

1. Dispatch **Prepare release metadata**, select the target version and
   optionally the previous stable tag. Review the generated metadata PR.
2. Merge the metadata through the repository's normal development process.
   For Fluidd and Mainsail, promote develop to master before releasing.
3. From the production main or master branch, dispatch **Release**. The
   workflow builds the component payload and attaches the reviewed metadata
   and manifest. Prereleases remain drafts until the owner publishes them.

## Legacy distribution approval and publication

1. Dispatch Package Feed **Build Platform APK feed** for the selected
   Platform release. The workflow resolves the latest published component
   releases, dependencies, layouts and next feed number for that Platform major.
2. Review the signing environment. Package Feed signs and verifies the
   candidate with its protected private key and publishes the signed bundle.
3. K2 Unlocked's **Propose signed APK feed** workflow detects the candidate,
   checks its signature against the pinned public key and opens a PR to
   develop containing the immutable bundle tag and SHA-256. Runs use the
   repository's own GitHub token, not a personal access token.
4. Review and merge that PR, then promote develop to main. Dispatch
   **Deploy GitHub Pages** on main to publish the exact reviewed snapshots.
   The registry keeps previous Platform major channels.

Historical bundles remain in Package Feed releases. Do not replace a
published APK version/revision or write the private signing key to source.

## Distribution release and firmware assembly

For a component-only release, publish the approved compatible package set
and distribution manifest. For a complete firmware release, install the same
pinned packages into the staged Platform root filesystem through APK,
preserving package ownership and dependency state. Provision the correct
repository and public key before packing the target slot image.

Validate against the [OTA preparation rules](ota-package-preparation.md)
and verify initial package inventory, file ownership, runtime dependencies,
service startup, update persistence and recovery before release publication.
Keep integration and hardware acceptance evidence with the release rather
than treating successful APK installation as proof of printer readiness.
