# Updates and recovery

Scope and sources: [K2 Plus 1.1.8.0 baseline, E1–E4](README.md).

## Package and installer

The inspected `.img` is a CRC/newc cpio archive containing `sw-description`, `uboot`, `kernel`, `rootfs`, and `cpio_item_md5`. `rootfs` is SquashFS. CRC/MD5 checks establish consistency; they do not authenticate a release. Record the official source and SHA-256, and authenticate K2 Unlocked releases separately.

`sw-description` defines `stable,now_A_next_B` and `stable,now_B_next_A`. Each writes the inactive kernel/rootfs pair, invokes the **`awuboot` bootloader handler**, and updates boot environment values. A normal vendor image therefore affects more than the operating-system slot. `/sbin/swupdate_cmd.sh` manages `swu_*` parameters, `old_version`, and the update log at `/mnt/UDISK/swupdate.log`.

On the tested printer:

| Storage | Mapping / behavior |
| --- | --- |
| `bootA` / `bootB` | Kernel slots, 16 MiB each |
| `rootfsA` / `rootfsB` | Root slots, 300 MiB each; `/dev/mmcblk0p6` / `p7` |
| `rootfs_data` | Shared 256 MiB writable overlay, mounted at `/overlay` |
| `UDISK` | Shared persistent files at `/mnt/UDISK` |
| `env` / `env-redund` | Redundant boot environment |

The running read-only root appears at `/rom`; `/overlay/upper` supplies shared modifications. **Switching slots does not remove custom startup scripts, service changes, or configuration overrides.** Reinstalling a stock image alone does not establish a stock runtime.

## Stock restoration procedure requirements

1. Identify the exact model/board/structure and active slot from both boot environment and running root device. Verify idle state and zero heater targets.
2. Back up and checksum recovery-critical partitions, the bootloader region, shared overlay, installations, configurations, and protected data. Keep a verified copy off the printer. See [identity preservation](identity-and-user-data.md).
3. Obtain the correct official image; verify version, hardware selection, archive/payload consistency, transfer hash, and vendor dry run. Inspect bootloader and peripheral-update behavior before execution.
4. Snapshot the exact startup/configuration state. Disable custom boot hooks and services; restore vendor startup, API, and web-server paths. Retain network/SSH access, identity, user data, and calibration.
5. Install with the vendor updater into the inactive slot. Independently hash the written payload bytes, check boot selection, then reboot.
6. Verify the running root device, version, stock service paths, MCU/API readiness, motors/CFS status, and protected data. Record any startup recovery behavior.
7. To return to OpenKlipper, restore its startup files, service links, boot flag, and intended slot. Keep version metadata accurate for the actual contents of both slots, then verify backend and native-screen readiness.

This is a development procedure specification, not a generic flashing script. Device mappings and recovery actions must be validated for each model. Do not change or delete a mounted overlay's backing files directly.

## Startup and peripheral findings

Stock `/etc/init.d/klipper` selects a configuration by factory fields and refreshes persistent configuration; version migration carries the existing `SAVE_CONFIG` block forward. Restoration must preserve the calibration block and avoid blindly replacing user settings.

`/etc/init.d/mcu_update` handles main/nozzle and RS-485 devices. Manufacturer guidance also describes CFS updates through the printer. Treat controller/bootloader changes as separate update operations; OS rollback does not necessarily undo them.

During E3, the first stock connection hit `key298`: Linux MCU `rpi` was shutdown. The stock runtime automatically retried and reached ready around 100 seconds into boot, without manual intervention. The exact process responsible for that retry has not been traced. Readiness checks must observe actual recovery, not merely a running process or a fixed short delay.

## USB, online updates, and future acceptance

Creality documents USB `.img` installation and account-linked online updates with automatic restart, followed by calibration. E3 exercised the vendor updater over SSH, **not** the USB UI, cloud update flow, or post-update calibration.

K2 Unlocked must test USB recovery, stock downgrade/version acceptance, shared-data migrations, boot-success confirmation, automatic fallback, and interrupted updates. A/B partition names alone do not prove those behaviors. Kernel/rootfs, bootloader, peripheral firmware, and component packages need explicit compatibility and rollback rules.
