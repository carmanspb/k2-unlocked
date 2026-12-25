# Firmware assembly and package preparation

Read the [development guide](../docs/development/ota-package-preparation.md) for artifact contracts, protected storage, assembly and recovery rules.

`prepare_ota.py` validates locally supplied, checksum-pinned platform/component artifacts and creates an offline workspace. `protected-paths.json` defines forbidden filesystem destinations and reserved filenames. `manifest.example.json` illustrates the input format with nonfunctional placeholder hashes.

The command prepares inputs for the separate signed OTA workflow; the assembly commands below produce the manual A/B firmware ZIP. Installation and release publication are separate operations. No stock Creality root filesystem is used as a template.

## Assemble a SquashFS firmware trial

The manual **Prepare K2 Unlocked release draft** action runs on main and
fetches the approved feed and published Platform assets. It prepares a draft
release for owner review; it does not publish or deploy Pages.

For a local distribution build, use an approved signed APK feed, the matching
Platform rootfs and its tooling, and the shared kernel bundle. Put the
artifacts in one directory and use schema 2 with the four roles below.
The feed must match a checksum in config/apk-feeds.json, use the pinned
public key, and have been validated against the selected Platform rootfs.

| Role | Archive contents |
| --- | --- |
| platform | Published Platform rootfs.tar |
| kernel | Matching shared kernel manifest, boot image and modules |
| platform-tools | Platform slot packing and staging sources at the same revision |
| apk-feed | Approved Package Feed apk-feed.tar.gz |

Assembly installs the signed packages offline in Docker with APK and
--no-scripts, verifies unchanged Alpine packages, and preserves APK state.
For schema 2, use Platform tools that accept `--upper-tar`. The slot packer
receives a compressed-base input and a separate archive containing installed
K2 files and APK state. The original merged tar remains the input to validation
and license export. Model checks read back the writable image before bundling.
Each slot owns its own application installation and updates.
Assembly provisions the public key and Platform-major repository configuration.
Standard APK images start Creality Bridge in the default OpenRC runlevel.
On a fresh installation, Creality Print is enabled on the local network and
Creality Cloud stays off until the owner enables it.

Schema 1 remains available for local developer trials with manually
supplied component archives. Both schemas use an artifacts object keyed by role. Each
record uses the fields `repository`, `branch`, `revision`, `filename`, and
`sha256`. The legacy schema 1 artifact roots are as follows.

| Role | Archive contents |
| --- | --- |
| `platform` | Platform `rootfs.tar` from the service-free base build, with the filesystem at the archive root |
| `kernel` | The shared kernel manifest, Android boot image, and `modules.tar` |
| `platform-tools` | Platform slot packing and staging sources at their repository paths, from the same revision as `platform` |
| `platform-services` | The Linux ARMv7 services package containing the splash and `k2-boot-cleanup` |
| `config` | The Config repository's `printer/` and `services/` directories |
| `klipper`, `moonraker`, `camera`, `touchscreen` | Each application's runtime tree |
| `fluidd`, `mainsail` | Each built web application's files, with `index.html` at the archive root |

The assembler installs the splash and enables boot cleanup for standard
firmware. Developer Boot is assembled locally with its own storage and
optional startup report services.

Both assembly schemas install `k2-logs` at `/usr/bin/k2-logs`. See
[Collect printer logs](../docs/development/collect-printer-logs.md) for usage
and source locations.

Firmware assembly includes the files in `assets/licenses/` under
`/usr/share/licenses/`. The firmware ZIP exports the licenses from that same
verified assembled filesystem. For APK-based Camera releases, verify that
the exported license directory contains k2-unlocked-camera/LICENSE and
k2-unlocked-camera/THIRD_PARTY_NOTICES.md from the selected Camera package.

The commands write new output files. Use the same input manifest for staging,
packing, and bundling. Validation and packing record its digest in their
receipts so an existing root filesystem cannot be bundled with a different
kernel or application build. Set
`INPUTS` to the manifest, `ARTIFACTS` to the archive directory, `WORK` to a
writable output directory, and `ARM_MUSL_CC` to the ARM musl compiler.
Install `sqfstar`, `mke2fs`, `debugfs`, and `e2fsck` on the build host.

```sh
python3 packaging/verify_trial_inputs.py \
  --manifest "$INPUTS" --artifacts "$ARTIFACTS"
python3 packaging/stage_trial_rootfs.py \
  --manifest "$INPUTS" --artifacts "$ARTIFACTS" \
  --output "$WORK/assembled-rootfs.tar"
python3 packaging/validate_trial_rootfs.py \
  --rootfs-tar "$WORK/assembled-rootfs.tar" --output "$WORK/validated-tree.json"
python3 packaging/pack_trial_slot.py \
  --manifest "$INPUTS" --artifacts "$ARTIFACTS" \
  --rootfs-tar "$WORK/assembled-rootfs.tar" --receipt "$WORK/validated-tree.json" \
  --cc "$ARM_MUSL_CC" --output "$WORK/rootfs.ext4" > "$WORK/slot.json"
python3 packaging/bundle_assembled_trial.py \
  --manifest "$INPUTS" --artifacts "$ARTIFACTS" \
  --slot "$WORK/rootfs.ext4" --receipt "$WORK/slot.json" \
  --rootfs-tar "$WORK/assembled-rootfs.tar" \
  --output "$WORK/assembled-trial.zip"
```

The bundle contains the two firmware images, manifest, standalone
`k2-install.py`, `k2-switch.py` when supplied by the Platform tools, the
README, and licenses extracted from the verified assembled root filesystem. The bundle stage prints the manifest SHA-256. Record it as
`MANIFEST_SHA256` if you want the installer to verify the reviewed manifest.

Copy the reviewed bundle to a private directory on the printer. The manual
installer currently qualifies the reference K2 Plus layout. The installer
accepts `-h` or `--help`, and displays help when run without arguments. With physical
trial authorization, run as root:

```sh
umask 077
python3 -m zipfile -e assembled-trial.zip image
chmod 600 image/boot.img image/rootfs.ext4
python3 image/k2-install.py --help
python3 image/k2-install.py --boot-once --sha256 "$MANIFEST_SHA256"
```

After installing with the updated Platform tools, run the switcher from
Creality or K2 Unlocked:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py --slot A
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py --slot B
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py --opposite
```

Choose one command. The switcher changes the default for the next normal
reboot. It uses the system already installed in the selected slot.
`--opposite` selects the slot opposite the current default. The installer’s
`--install` action still installs and selects the inactive slot directly.
If the running and default slots differ, select the running slot or
reboot to the default before installing again.

## Firmware updates from the printer

The [assembly action](../.github/actions/assemble-firmware/action.yml)
pins the RAM updater source separately from the Platform release. To ship
an updater fix, review and update that commit pin. The packer takes runtime
files from the assembled root filesystem and binds `updater.cpio.gz` to the
exact ZIP digest. The updater requires a version of `k2-application-settings`
with `-merge-printer` support and both model templates from the assembled
image. Include Platform Services when first releasing this change.
The manual installer still uses the selected Platform tools.

Assembly copies `/etc/alpine-release` from the image into the ZIP manifest
as `alpine_version`. Pages signs it as `alpine` when present. Older ZIPs
remain usable without this field.

Full candidate finalization requires both the updater and the manual ZIP. Historical ZIP-only releases remain available for manual
installation. See [on-printer firmware upgrades](../docs/development/firmware-upgrades.md)
for the automatic download, trial boot and confirmation sequence.

Run **04 Deploy GitHub Pages** from `main` after publishing a firmware
release. The same deployment stages APK feeds and signed firmware metadata.
No separate signing command or metadata commit is needed.

Configure `APK_SIGNING_PRIVATE_KEY` once in the distribution repository's
`github-pages` environment. Use the same PEM key as the APK feed. The
deployment verifies signatures against `config/k2-unlocked.rsa.pub` before
uploading the site. PR checks use throwaway keys.

Pages selects the highest published firmware version per channel with both
`k2-unlocked-v<version>.zip` and `updater.cpio.gz`. It checks both downloads
against the release asset digests and includes the GitHub release notes
when they fit. Older manual releases with assembly inputs supply the lookup
for printers that lack a firmware version file.

| Release tag | Published metadata and signature |
| --- | --- |
| `vX.Y.Z` | `/firmware/latest.json` and `/firmware/latest.json.sig` |
| `vX.Y.Z-beta.N` | `/firmware/beta/latest.json` and `/firmware/beta/latest.json.sig` |
| `vX.Y.Z-alpha.N` | `/firmware/alpha/latest.json` and `/firmware/alpha/latest.json.sig` |

Drafts and APK-only releases do not provide firmware offers. Without any
eligible releases, Pages can still deploy the site and APK feeds without
a signing key. With eligible releases, missing credentials or a failed
verification stop deployment before the current site changes.

An interrupted write leaves Creality selected. Preserve the staged files
for recovery. The updater archives configuration and replaces the writable
filesystem. It cannot roll back to the previous K2 image.
