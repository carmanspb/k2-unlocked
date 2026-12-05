# Package releases

**Status: Target architecture.** This specification defines the intended
release process. Existing build commands remain authoritative until migrated.

## Component packaging

Each component repository owns its package recipe and invokes it from its
release workflow. Use `packaging/APKBUILD` for a single package or
`packaging/PACKAGE/APKBUILD` for independently packaged services.

| Requirement | Rule |
| --- | --- |
| Name and version | Use the [package inventory](../distribution%20and%20updates/distribution.md#package-ownership) and independent component versions; increment the APK revision for packaging-only changes. |
| Architecture | Use `noarch` for architecture-independent assets; build native code for the pinned ARMv7 Alpine/musl target. |
| Dependencies | Declare runtime, service and platform compatibility requirements; use the target's pinned runtime and toolchain. |
| Payload | Include owned application files, licensed assets, generic defaults and service definitions. Do not include source workflows or build tooling. |
| Configuration | Keep printer-specific settings, calibration and secrets outside packages. |
| Hooks | Keep installation hooks minimal and repeatable. The update coordinator manages service activation and migrations. |
| Validation | Check payload paths, permissions, dependency closure, licenses and package install/upgrade behavior. |

## Component release

1. Build from the selected immutable source revision using locked inputs.
2. Produce the APK and run package validation on the target runtime.
3. Create a GitHub Release containing the versioned APK, checksums and a
   release manifest with source revision, build provenance, architecture,
   compatibility requirements and artifact digests.
4. Retain existing ZIP or TAR artifacts where consumers require them.

Component releases are candidates, not production approval. A component
release must not directly publish to the stable printer repository.

## Distribution approval and publication

1. Select exact candidate artifacts in the distribution manifest.
2. Verify provenance, hashes, package metadata, compatibility and concrete
   dependency resolution. Test the selected combination; reject conflicting
   file ownership and writes to protected paths.
3. Sign approved packages in the protected distribution release environment.
   Record the final signed artifact digests separately from candidate digests.
4. Generate and sign the target-compatible index for each generation,
   channel and architecture. Retain the packages needed for supported
   updates and rollback.
5. Deploy the complete repository snapshot to GitHub Pages. Verify the
   published index, package downloads and signatures using the target APK
   client before promoting a release to stable.

Only the distribution controls production signing and publication. Keep
the private key out of component jobs and release artifacts. Provision
replacement public keys through an authenticated update before changing
the production signing key. Never disable signature checks on printers.

Retain historical artifacts in GitHub Releases. Never replace an artifact
under an existing version and revision. Withdraw defective packages from
new update selection while preserving recoverable versions. Keep package
retention within the [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits).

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
