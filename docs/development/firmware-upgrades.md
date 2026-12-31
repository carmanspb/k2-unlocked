# On-printer firmware upgrades

K2 System downloads the firmware ZIP and `updater.cpio.gz` after the user
confirms an upgrade. The updater runs in RAM so it can replace the K2 Unlocked
slot the printer just booted from. The other slot holds Creality for recovery.

For a [first installation](https://k2unlocked.org/install.html) ([Markdown](../../site/content/get-k2-unlocked/02-install.md)), use the firmware ZIP
and follow the Compatibility Check instructions. There is no separate updater
download for the user.

## How an upgrade reaches the printer

1. [Assembly](../../packaging/firmware_installer.py) builds the RAM updater
   from the [reviewed Platform updater source](../../.github/actions/assemble-firmware/action.yml)
   and the target image's runtime. A new Platform build uses its exact selected
   revision. Reusing a Platform release keeps the root filesystem and kernel;
   the version job resolves the current reviewed updater branch (main for stable,
   develop for testing) once and records its exact revision in the firmware ZIP.
2. After publication, [04 Deploy GitHub Pages](../../.github/workflows/pages.yml)
   publishes stable metadata; [testing Pages](https://github.com/carmanspb/k2-unlocked-package-feed/actions/workflows/development-pages.yml)
   publishes alpha and beta metadata. Each verifies both asset
   digests and signs the metadata. See the [deployment checks](../release-orchestration/release.md#step-6-deploy-and-verify-updates).
3. [K2 System](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/services/k2-system/firmware.go)
   takes the installed APK channel from the printer's `/etc/apk/k2-unlocked.repositories`
   and stores the firmware release channel preference separately on UDISK.
   It verifies the exact bytes of each eligible channel's `latest.json` against
   `latest.json.sig` with `/etc/apk/keys/k2-unlocked.rsa.pub` before using the
   metadata.

K2 System reads the installed version from `/etc/k2-unlocked/firmware-version`.
On older images it looks up `/etc/k2-unlocked/assembly-inputs.sha256` in
the signed assembly map. An unidentified build cannot accept an offer.

When both the installed and target releases are stable, K2 System offers a strictly newer full firmware release if the exact
production Platform version, kernel release, or Alpine Linux version changes.
It compares the signed fields with `K2_PLATFORM_VERSION` in
`/usr/lib/os-release`, `/proc/sys/kernel/osrelease`, and `/etc/alpine-release`.
Older metadata omits Alpine. A refreshed installer with the same base and
newer component packages leaves stable printers on their existing
[major-scoped APK feed](../distribution%20and%20updates/updates.md).

The firmware release channel controls discovery: Stable considers stable, Beta
considers beta and stable, and Alpha considers alpha, beta and stable. K2
System offers the highest eligible signed full firmware version that is strictly
newer than the installed version, in semantic version order. Stable outranks
beta, and beta outranks alpha, at the same numeric version. A newer numeric
alpha version outranks an older beta. An eligible testing release can
change packages without changing the Platform, kernel, or Alpine. Package-only
releases do not create firmware offers. Testing images use
[version-specific feeds](../release-orchestration/candidate-releases.md#platform-specific-testing-repositories);
legacy major-scoped testing feeds remain valid.

Use the normal firmware upgrade check to find the release. Review and confirm
an offer before upgrading. Changing the firmware release channel, checking or
staging an offer does not change the installed APK feed. Booting the selected
firmware changes the installed feed to that image's repository.

Before offering a same-major Platform-only stable upgrade, qualify and
publish the updated K2 System package through the current major's stable
feed. Older installed K2 System builds that compare only the Platform major
cannot offer that upgrade until updated.

## From confirmation to restart

The touchscreen sends one JSON request per line to the printer's
`/run/k2-unlocked/system.sock`. A read-only status request looks like this.

```json
{"version":1,"method":"firmware.status"}
```

- `firmware.check` returns an offer or null. Its ID binds the signed release
  metadata except the descriptive release notes. A notes-only edit does not
  invalidate confirmation or a verified stage. Changes to versions, artifact
  hashes or other signed fields require a new confirmation. Each metadata
  document must pass signature verification.
  The ordinary request uses the selected firmware release channel. Stage and
  install use the exact signed release ID without a separate promotion flag.
  K2 System fetches the eligible signed metadata again before staging or
  installing and rejects a release ID that no longer identifies the selected
  offer. Optional channels can have no published `latest.json` (HTTP 404).
  Legacy builds that rely on the assembly map need their own signed metadata
  to identify the installed build. Signature, channel and transport errors
  stop the check.
- `firmware.install` takes the offer's `id` as `release_id` and requires
  `confirmed: true`.
  K2 System excludes concurrent package work, checks for an idle printer,
  unsaved hardware settings and active filament operations, and requires
  a clear printhead sensor. Unload filament or resolve an unknown sensor
  reading before retrying.
- [Staging](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/services/k2-system/firmware_stage.go)
  checks UDISK space, downloads both assets and verifies their hashes.
  A separate `firmware.stage` call is optional. Installation can reuse a
  verified stage for the same offer. The public `updater.cpio.gz` is named
  `installer.cpio.gz` inside `/mnt/UDISK/.k2-firmware-update/`.
- Acceptance starts asynchronous work. Follow `firmware.status` through
  download, preparation and restart. After a disconnect, reconnect and
  check status before sending another request.

The [handoff](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/platform/update/firmware_handoff.py)
checks the staged image, required UDISK directories and conflicting update
handoffs while K2 is still running. K2 System checks idle and heater state.
Only then does the launcher load the kernel and RAM updater with kexec.
K2 System stops services before the kernel switch.
The touchscreen and SSH can disconnect here. Neither download nor handoff
writes the firmware partitions. Even when the kernel version is unchanged,
kexec starts the installer in RAM so the running K2 slot can be replaced.
The installer verifies which kernel booted. It runs no separate Compatibility Check.

## What the RAM updater changes

[The RAM updater](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/platform/update/firmware_ram.py)
checks the model, target kernel, UDISK and both slot identities. Either A
or B can hold K2 Unlocked. The running slot and the user's default can differ.

Before selecting Creality or writing any partition, the updater checks
the configuration layout and reset prerequisites. An active handoff or
invalid legacy version record stops the operation. Current installations
need no legacy version record. The updater checks again before deletion
in case the backup or settings changed after the initial checks.

1. [Archive and verify the configuration](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/platform/update/firmware_config.py)
   under `/mnt/UDISK/.k2-unlocked/printer_data/config/backups/config-firmware-*.tar.gz`.
   This includes printer settings, calibration and K2 service settings.
   Existing backups, `.tk` and Moonraker secret files are excluded.
   The updater runs the new image’s K2 Application Settings service in RAM.
   It merges the live Klipper `SAVE_CONFIG` block into the matching K2 Plus or
   K2 Pro template, matching hardware selections in `printer-overrides.cfg`
   and supported settings in `cartographer.cfg`. A malformed block stops the upgrade before slot selection or writes.
2. Record the original default, K2 slot and target identity in `pending.json`
   in the staging directory. Select Creality as the persistent default and
   verify the selection before writing either partition.
3. Write and read back `rootfs.ext4`, then `boot.img` on the K2 slot.
   The fresh writable filesystem replaces local modifications and extra
   installed applications. There is no writable filesystem backup.
4. After both readbacks pass, install the merged configuration files when
   present. Clear other archived settings so startup creates fresh defaults.
   Preserve touchscreen preferences and setup completion. Keep previous
   backups, shared G-code and timelapses. Users can download the archive
   from **Configuration Files → backups** in Fluidd or Mainsail.
5. Write `verified.json` and request a one-time boot into K2 Unlocked.
   Creality remains the persistent default during the trial.

## What counts as success

The **new image's** [K2 System](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/services/k2-system/firmware_confirm.go)
checks the signed stage, both records, boot origin, running slot, assembly
and kernel. It allows up to three minutes for the one-time boot request to
clear and for Klipper, Moonraker and the touchscreen services to become ready.
It restores the automatic package setting and the user's previous boot
default, records confirmed completion, then retires and removes the stage. The
firmware release channel preference stays on UDISK. Automatic package updates are
off by default. Upgrades retain the existing preference. A restart can
retry cleanup.

Record the original default before a test. After boot, check
`firmware.status` and compare these read-only results on the printer.

```sh
cat /etc/k2-unlocked/firmware-version
uname -r
/usr/libexec/k2-unlocked/boot-selection default
tail -n 40 /mnt/UDISK/K2-upgrade.log
```

Verify the expected build, restored default, configuration archive and
removal of both `.k2-firmware-update` and `.k2-firmware-update.retired`
from UDISK. A successful trial can leave Creality as default if that was
the user's original choice. A same-version lab reinstall cannot demonstrate
normal offer discovery.

| Observation | What to check |
| --- | --- |
| No offer | Check publication, channel, signature, installed identity and the version rule above. |
| Failure before fallback selection | Check preflight, staging and backup errors. The original default may still be active. |
| Write failed or trial did not confirm | Creality provides recovery once selected. The old K2 image may already be overwritten. Preserve the stage and log. |
| Log ends at the one-time boot request | Check the new K2 System's confirmation result. The RAM log ends before confirmation. |
| Default restored but staging files remain | Inspect cleanup errors and the target image's K2 System version. Older builds may expect a previous writable backup. |

Never interrupt a partition write or delete pending records to force success.
If the RAM maintenance screen reports a failure, follow its power-cycle
instruction and save the indicated UDISK report if available. The screen does
not assume a recovery destination.
The next firmware handoff replaces `/mnt/UDISK/K2-upgrade.log`. Cleanup
and APK updates leave it in place.

## Local regression checks

Run each command from the root of the named repository. These tests exercise
the release and upgrade logic without flashing a printer.

| Repository | Command |
| --- | --- |
| K2 Unlocked | `python3 -B -m unittest discover -s packaging/tests -p 'test_firmware*.py'` |
| K2 Unlocked | `python3 -B -m unittest discover -s packaging/tests -p 'test_finalization_assets.py'` |
| Platform | `python3 -B -m unittest discover -s platform/tests -p 'test_firmware*.py'` |
| Platform Services | `go test ./services/k2-system -run 'Firmware\|PromotionRetry\|RetirementRetry'` |
