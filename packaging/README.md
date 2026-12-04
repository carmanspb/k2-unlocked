# OTA package preparation

Read the [development guide](../docs/development/ota-package-preparation.md) for artifact contracts, protected storage, assembly and recovery rules.

`prepare_ota.py` validates locally supplied, checksum-pinned platform/component artifacts and creates an offline workspace. `protected-paths.json` defines forbidden filesystem destinations and reserved filenames. `manifest.example.json` illustrates the input format with nonfunctional placeholder hashes.

The command prepares inputs; image creation, installation and release publication are separate operations. No stock Creality root filesystem is used as a template.

## Assemble a SquashFS firmware trial

Use the Platform rootfs archive and its tooling, the shared kernel bundle,
and the selected component artifacts. Put the artifacts in one directory
and record their repository, branch, exact Git revision, filename, and
SHA-256 in the trial input manifest. Each local tarball can be replaced by
the equivalent pinned release asset as projects publish it.

The manifest uses schema `1` and an `artifacts` object keyed by role. Each
record uses the fields `repository`, `branch`, `revision`, `filename`, and
`sha256`. The artifact roots are as follows.

| Role | Archive contents |
| --- | --- |
| `platform` | Platform `rootfs.tar`, with the filesystem at the archive root |
| `kernel` | The shared kernel manifest, Android boot image, and `modules.tar` |
| `platform-tools` | Platform slot packing and staging sources at their repository paths, from the same revision as `platform` |
| `platform-services` | The Linux ARMv7 services package |
| `config` | The Config repository's `printer/` and `services/` directories |
| `klipper`, `moonraker`, `camera`, `touchscreen` | Each application's runtime tree |
| `fluidd`, `mainsail` | Each built web application's files, with `index.html` at the archive root |

The commands write new output files. Use the same input manifest for staging,
packing, and bundling. Validation and packing record its digest in their
receipts so an existing root filesystem cannot be bundled with a different
kernel or application build. Set
`INPUTS` to the manifest, `ARTIFACTS` to the archive directory, `WORK` to a
writable output directory, and `ARM_MUSL_CC` to the ARM musl compiler.
Install `sqfstar`, `mke2fs`, and `e2fsck` on the build host.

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
  --output "$WORK/assembled-trial.zip"
```

The bundle stage prints the manifest SHA-256 required by its Platform stager.
Copy the bundle to a private directory on the printer and verify the ZIP
checksum before extracting it. Run the following commands as root from that
directory. The stager requires both extracted payload files to have mode
`0600`.

```sh
umask 077
python3 -m zipfile -e assembled-trial.zip image
chmod 600 image/boot.img image/rootfs.ext4
python3 image/stage-once.py --check image --sha256 "$MANIFEST_SHA256"
```

The preflight verifies the persistent default, the running slot, and the
inactive targets.
Use `--overwrite-inactive` for initial staging. After returning to stock
and running `--cleanup`, use `--boot-staged` with the same bundle and
manifest digest to verify the inactive payloads and request another
one-time boot without rewriting them.

An assembled trial can change the bytes of its root partition when it uses
the writable layer. The stager checks the complete inactive payload against
the reviewed manifest and stops if those bytes have changed. To retest a
previously booted image, return to Creality, compare the immutable SquashFS
and slot init against the original bundle from a read-only mount with
journal replay disabled, and review the changes to the writable layer.
Record a verified read-only snapshot of the inactive root partition and
use a manifest that pins that snapshot together with the original boot
image. Pass the reviewed snapshot bundle to `--boot-staged`.

## Legacy ext4 Developer Boot assembly

Prepare an application overlay from selected component build outputs. The
Klipper input must contain `klippy/klippy.py` and an ARMv7 musl
`klippy/chelper/c_helper.so` built from the same source, plus the bundled
`lib/cartographer/` tree. If the exported Klipper
artifact omits `klippy/.version`, pass its revision with `--klipper-version`.
The Moonraker input
must contain `moonraker/moonraker.py`. Supply the ARMv7 camera executable,
the two production website directories, and a Config export containing
`config/` and `init.d/`.

```sh
python3 packaging/prepare_trial_overlay.py \
  --klipper "$KLIPPER" --moonraker "$MOONRAKER" --camera "$CAMERA_BINARY" \
  --fluidd "$FLUIDD_DIST" --mainsail "$MAINSAIL_DIST" --config "$CONFIG" \
  --profile "$PROFILE" --output "$OVERLAY"
python3 packaging/assemble_developer_boot.py \
  --base "$DEVELOPER_BOOT_ZIP" --overlay "$OVERLAY" --output "$TRIAL_ZIP"
```

The assembly needs `debugfs` and `e2fsck` from e2fsprogs. It adds
files to a private copy of the base filesystem and rejects conflicts with
existing files. It applies the OTA protected-path and content checks to the
overlay before modifying the filesystem. It keeps the trial boot image and staging scripts, checks
filesystem geometry and integrity, and prints the manifest digest expected
by the Platform stager. Use Platform's documented developer-boot workflow.

The overlay contains the selected profile and component settings under
`/etc/k2-unlocked/defaults/trial/`. The selected profile is named
`printer.cfg`. After booting into the assembled trial, run
`/usr/libexec/k2-unlocked/setup-developer-trial` over SSH as root. It checks
the UDISK config directory, installs missing settings, prepares service
permissions and runtime paths, and starts the applications through OpenRC.
It stops if an existing setting differs from the assembled default. When
restaging an already verified trial, pass `--keep-existing-config` to retain
its live settings and copy only missing files. The trial
service copies depend on `k2-storage` and are generated from the Config inputs. The nginx trial configuration serves precompressed frontend assets
to fit the fixed-size slot. The Klipper payload includes the host software, its bundled Cartographer
runtime, the USB hub helper when present, and the license. MCU source, SDKs,
build output, tests, documentation, and example profiles stay in the build
tree. Use the Config and Moonraker revisions that disable those roots.
