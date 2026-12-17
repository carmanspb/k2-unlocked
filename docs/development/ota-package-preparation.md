# OTA package preparation

The [package release process](../release-orchestration/package-releases.md) defines the target APK-based
assembly and publication workflow. The procedures below describe archive-based
preparation until the APK workflow is implemented.

Firmware preparation selects approved component releases for K2 Unlocked.
The [assembly procedure](../../packaging/README.md) builds the manual A/B
firmware ZIP; signed OTA and vendor recovery packages are separate delivery
workflows. Publishing either package is a separate release operation. See the [repository ownership map](repository-layout.md) for component responsibilities.

## Firmware ownership and inputs

K2 Unlocked builds its own firmware. `k2-unlocked-platform` supplies the kernel and root filesystem; component repositories supply versioned application, service and configuration artifacts. Do not unpack an official Creality image as the build template or depend on a stock installation to supply missing runtime files.

Use the K2 Unlocked A/B firmware ZIP for manual installation. Creality-compatible containers and installation protocols belong to separate vendor recovery or future verified OTA delivery where required by the hardware. An official Creality image is a separately verified recovery input, not an ingredient in the K2 Unlocked distribution.

The distribution manifest selects an exact release and SHA-256 for every input. Download approved release assets before preparation; do not resolve `latest` or pull source branches during assembly. Verify publisher authenticity separately: a checksum only establishes agreement with the manifest. Preserve upstream attribution and include the required licenses with each component.

## Preparation command

Run from the repository root with Python 3.11 or newer:

```sh
python3 packaging/prepare_ota.py \
  --manifest work/ota-manifest.json \
  --artifacts-dir work/downloads \
  --work-dir work/ota-package
```

The manifest format is illustrated in [manifest.example.json](../../packaging/manifest.example.json). Its filenames and zero hashes are placeholders; replace them with the approved release assets and their actual hashes. Hardware selectors describe a model, board and structure revision, never an individual printer.

The command requires our platform's `kernel` and `rootfs-tree` inputs. Each additional component supplies one `rootfs-tree` artifact. These are gzip-compressed or uncompressed tar archives whose member paths are relative to the target root filesystem, such as `usr/share/k2-unlocked-touchscreen/`. No per-package destination override is accepted. Kernel input is an opaque platform artifact whose checksum is verified; this command does not establish that it can boot.

Use regular files and directories without PAX metadata, sparse files, privileged modes, symbolic links, hard links or special files. Component archives must include complete runtime dependencies within their owned paths. Platform filesystem links and device nodes need an explicit, reviewed assembly mechanism rather than an archive exception that can redirect component writes. Each rootfs archive is limited to 100,000 entries and 512 MiB of declared file content.

Preparation verifies and copies input artifacts into a temporary workspace, inspects their contents, then publishes the workspace only when every check passes. It refuses an existing destination. It produces:

```text
inputs/<component>/<artifact>   Verified copies of pinned inputs
manifest.json                  Portable copy of the selected manifest
protected-paths.json            Copy of the applied filesystem policy
preparation.json               Validated path inventory and preparation stage
rootfs/                        Empty assembly destination
image/                         Empty image staging directory
output/                        Empty package output directory
```

It does not unpack into `rootfs/`, generate SquashFS/cpio, authenticate publishers, execute package hooks, install firmware or publish a release. Its `inputs-validated` result must not be treated as a bootable or validated OTA image.

## What must be preserved

All absolute paths in this section are **printer filesystem paths**. The [protected storage map](../stock-creality/preservation-map.md) describes the underlying storage and dependencies.

| Preserve | Package and installer rule |
| --- | --- |
| Factory serials, MAC addresses, manufacturing records and hardware-bound identity | Never distribute reference-printer values or write the factory record store, `private`, controller NVM, EEPROM, RPMB or OTP/eFuses as part of an ordinary OS update. |
| Partition table, boot resources and redundant environment | Do not repartition or ship raw whole-disk/prefix images. Restrict boot-environment updates to reviewed slot/version keys; preserve identity-bearing entries. Bootloader changes require a separate compatibility and recovery plan. |
| Creality account binding and user state | Preserve the complete `/mnt/UDISK/creality/userdata/` tree, including cloud, configuration and CFS/material state. Disabling the optional bridge does not authorize deleting these files. |
| Calibration and printer configuration | Preserve `/mnt/UDISK/printer_data/config/`, other installed configuration trees, includes, `SAVE_CONFIG`, device mappings and service databases. Apply explicit schema migrations with a recoverable snapshot; do not replace them with build-machine copies. |
| Network access and local authentication | Preserve writable Wi-Fi/network configuration, SSH identity, authorized keys and local credentials. Generate new per-device values on-device only where absent; never supply a reference printer's credentials. |
| User files and shared filesystem state | Preserve `/mnt/UDISK`, `/overlay`, backups and application preferences. A/B OS slots share these; a slot switch does not undo changes to them. |
| Previous working firmware combination | Retain a matching kernel/rootfs pair and compatible configuration/component versions. Host rollback does not reverse MCU, motor, CFS or other peripheral flashing. |

Distribute generic configuration defaults under an application-owned path such as `/usr/share/k2-unlocked-config/`. Runtime configuration and generated device values stay separate. Generic credentials or device records must not be embedded in that defaults tree either.

## Enforced filesystem boundaries

[protected-paths.json](../../packaging/protected-paths.json) is the version-controlled policy used by the preparation script. Both platform rootfs-tree and component archives receive the same checks; changing the policy requires review.

- Only `bin/`, `sbin/`, `lib/`, `usr/`, `etc/` and `opt/` are eligible roots. This excludes all package entries under `mnt/`, `overlay/`, `rom/`, `dev/`, `boot/`, `root/`, `home/`, `tmp/`, `run/`, `proc/`, `sys/` and `var/`, including newly named files beneath them.
- Protected subtrees include `etc/config/`, `etc/wifi/`, `etc/dropbear/`, `etc/ssh/`, `etc/sysConfig/` and `usr/share/cert/`. Protected files include local authentication, machine identity and host/network records listed in the policy.
- Reserved credential and factory-data names are rejected anywhere in an archive, including `.ssh`, cloud-account filenames, manufacturing records, serial/MAC field files, SSH host keys and files with a `.key` suffix. Backup variants separated by `.`, `_` or `-` are blocked too; renaming a protected file to `.bak` does not make it distributable.
- Private-key PEM content is rejected, as are `SAVE_CONFIG` blocks in `.cfg` templates. These checks supplement the [privacy policy](documentation-privacy.md); they cannot recognize every possible credential or personal value.
- Absolute paths, traversal, links, extended metadata, special entries and privileged modes are rejected. Two artifacts cannot own the same file or replace another file's parent directory. Shared directory records are allowed.

Archive checks protect payload destinations. They do not prove that executable code or service startup scripts will preserve data at runtime. Review those side effects separately. Any later extraction/assembly stage must reverify hashes and apply the same policy to its actual writes, then audit the finished filesystem. Do not invoke a general-purpose extractor on unverified inputs or bypass policy to resolve a package conflict.

## Assembly and image creation

The complete package pipeline must:

1. Verify approved artifact provenance, hashes, architecture, hardware selectors and component compatibility; run input preparation.
2. Assemble our platform root filesystem and install the selected component trees with explicit file ownership. Generate reviewed platform links/device metadata and service integration. Keep user overrides outside replaceable defaults.
3. Validate the complete staged tree against protected paths and privacy rules, including licenses, runtime dependencies, service ownership, footprint and partition-size limits.
4. Build the root filesystem image. For SquashFS, follow the [slot packaging step](#squashfs-root-filesystem-payload). Pair the root filesystem image with the selected Platform kernel.
5. Bundle the verified payloads with the standalone Platform installer, manifest, README, and extracted licenses. Authenticate the release separately from file checksums. Pin toolchain versions, timestamps and input hashes for reproducible builds.
6. Reopen the finished image and verify its contents, partition targets, sizes and hashes. Installation, boot/readiness, interrupted-update and recovery validation follow before release publication.

If a separate vendor-compatible OTA image is required, its model-specific
`sw-description`, CRC cpio container, compatibility integrity metadata, and
partition targets require their own verification. Do not copy a stock
descriptor that may invoke a bootloader handler into the manual installer.

Kernel/rootfs, bootloader and controller firmware are distinct update domains. Do not introduce peripheral flashing through an ordinary component package or hidden startup hook.

### SquashFS root filesystem payload

For a SquashFS firmware slot, start with the Platform build's `rootfs.tar`.
Add the selected applications, OpenRC definitions, defaults, and matching
kernel modules. After validating the complete staged tree, export it as a
tar archive that preserves numeric ownership and permissions. Run the
[Platform slot packer](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/docs/development/alpine-base.md#squashfs-slot-packer)
on that archive. The result is a 300 MiB ext4 container holding the compressed
SquashFS base and a dynamically sized writable ext4 image. Use a matching Platform tools bundle with `--upper-tar` support for
schema 2. Assembly validates the merged tree, then moves the feed packages'
files, the APK database and world file into the initial writable layer.
The packer preallocates the writable image inside the slot and verifies
at least 8 MiB of outer headroom and 32 MiB free inside the seeded image.
The build summary reports both figures. Neither layer uses Creality's
`rootfs_data` partition. Use the resulting image as the firmware rootfs payload.

## Installation, updates and rollback

**Manual A/B installation:** the standalone `k2-install.py` verifies the
package and installs the inactive slot with `--boot-once` or `--install`.
A one-time trial leaves the configured default unchanged. The standalone
`k2-switch.py --slot A` or `--slot B` command changes
that default without rewriting either slot or rebooting. The next installer
operation automatically clears recognized consumed one-time handlers. It doesn't back
up or restore the overwritten inactive pair. The Compatibility Check retains
its separate diagnostic backup and restoration requirements.

The manual package also includes standalone `k2-cleanup.py`. Platform tools
must export `cleanup_source` and the installer inventory module; assembly
requires these inputs instead of silently omitting the cleanup command.
The installer deploys the switcher and cleanup tool under
`/mnt/UDISK/.k2-unlocked/tools/`.

Owner setup keeps its launcher, downloaded package, and transient extraction
workspaces under `/mnt/UDISK/k2-unlocked/installation/`. The installer records
an owned-file inventory and the target slot before writing firmware, then marks
the receipt installed after payload verification. No startup service deletes
the download. The owner runs cleanup after accepting and normally booting the
installed default, or explicitly discards a trial after returning to the original
default. Cleanup preserves persistent data and refuses pending recovery or updates.

See [Remove installation files](../user-guide/install.md#remove-installation-files)
for the owner commands and the [Platform installation-file lifecycle](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/docs/development/installation-files.md)
for inventory, locking, and interruption handling.

**First installation over Creality:** the installer must work with the existing hardware layout and preserve protected storage. Establish the K2 Unlocked runtime from its complete platform image; snapshot any shared configuration before migration. Do not depend on leftover stock services or silently erase the shared overlay to get a clean boot.

**Separate signed maintenance updates:** select only distribution-approved compatible versions. A single update coordinator handles staging, idle-state checks, activation and health checks for all interfaces. Full OS updates use the inactive slot. Partial component updates need versioned installations and their own recoverable activation; they must remain compatible with the retained OS/configuration combination. Keep the previous working release until success is confirmed.

**Return to Creality:** use a verified official image matched to the hardware through the recovery path. Preserve identity and account state, disable only K2 Unlocked-owned hooks, and restore a compatible stock configuration without losing saved calibration. Do not infer an image's identity or trust from its filename or lower version number. Authenticate and validate recovery inputs before changing shared state; abort on backup/migration failure. Commit activation markers only after success and make retries recoverable.

A/B slots provide space for a previous OS; they do not establish automatic fallback, preserve shared schemas or reverse peripheral updates by themselves. Define and validate those behaviors in the installer and update coordinator rather than treating the preparation result as a rollback guarantee.

## Validation

Run the preparation regression checks from the repository root:

```sh
python3 -m unittest discover -s packaging/tests -v
```

Use synthetic artifacts for these tests. Never copy account files, real calibration, factory records or recovery backups into test fixtures or build inputs.
