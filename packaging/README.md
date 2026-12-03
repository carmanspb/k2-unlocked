# OTA package preparation

Read the [development guide](../docs/development/ota-package-preparation.md) for artifact contracts, protected storage, assembly and recovery rules.

`prepare_ota.py` validates locally supplied, checksum-pinned platform/component artifacts and creates an offline workspace. `protected-paths.json` defines forbidden filesystem destinations and reserved filenames. `manifest.example.json` illustrates the input format with nonfunctional placeholder hashes.

The command prepares inputs; image creation, installation and release publication are separate operations. No stock Creality root filesystem is used as a template.

## Developer-boot assembly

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
