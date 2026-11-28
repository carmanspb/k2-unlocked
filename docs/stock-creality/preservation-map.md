# Protected storage and rollback files

Scope: K2 Plus F008, board CR0CN240319C13, structure revision 0; official firmware 1.1.8.0; inspected **2026-11-27**. This is a preservation map, not a tested bare-metal restore procedure. All absolute paths below are **printer filesystem paths**. No account values, device identifiers, or private backup hashes are included.

## Factory identity outside the partitions

The inspected vendor `keybox` binary implements raw-eMMC secure storage beginning at **byte offset `0x600000` (6 MiB)** on `/dev/mmcblk0`. Its read functions compute:

```text
primary(item) = 0x600000 + item × 0x2000
mirror(item)  = primary(item) + 0x1000
```

Each copy occupies 4 KiB. Slot 0 is the storage map. The binary accepts indices through 32; conservatively retaining slots 0–32 covers **`[0x600000, 0x642000)`**, 264 KiB. This is specific to the inspected implementation, not a universal K2 offset specification.

The existing private eMMC-prefix backup contains a valid map CRC, matching primary/mirror copies for the populated records, and these registered object names: `sn`, `wifi_mac`, `model`, `board`, `pcba_test`, `struct_ver`, `key_burned_flag`, and `machine_sn`. The public model/board selectors match the reference hardware. A fresh **read-only** comparison confirmed the entire conservative identity range still matches the pre-install backup. No individual values or identity hashes were exported.

This maps the observed factory records physically. It does **not** establish the meaning of every secure object, all hardware-bound secrets, or a safe write/repair procedure. Preserve `key_burned_flag`; it is not authorization to re-burn keys. `/dev/sst_storage` was absent on the live reference system despite being referenced by the binary. `/dev/mmcblk0rpmb` was present; its contents, provisioning, and relationship to identity were not inspected. Never initialize RPMB or program OTP/eFuses as part of OS installation.

## Storage preservation matrix

| Storage | Preserve for | Required treatment |
| --- | --- | --- |
| Unpartitioned eMMC area before the first partition | Factory records, bootloader material, partition metadata and vendor copies | Discover actual partition boundaries; retain the complete area, not just named partitions. The reference prefix is 36 MiB and includes the 6 MiB identity store. Do not restore the entire prefix blindly. |
| Primary and secondary GPT metadata | Disk geometry and partition recovery | Preserve both copies and entry arrays; validate layout/CRCs without publishing disk GUIDs. Both live GPT header CRCs passed. The secondary GPT at disk end is outside the prefix backup. |
| `env`, `env-redund` | Boot selection, version/update metadata, network identity copies | Back up both. Names such as `mac`, `wifi_mac`, `bt_mac`, and `board` occur here too; values are private. Restore only deliberately selected boot/update state. |
| `boot-resource`, `bootA/B`, `rootfsA/B` | Known-good platform, boot resources and rollback slots | Retain matching kernel/rootfs pairs and a verified official package. These do not contain all shared state. |
| `private` | Reserved/vendor state | Retain conservatively. The reference backup was zero-filled; the observed factory identity is elsewhere. This is not permission to erase the partition or generalize to other boards. |
| `dsp0`, `rvA/B`, `rv_data` | Other platform firmware/state | Preserve until their exact role and update rules are established; names alone are insufficient evidence. |
| `rootfs_data`, mounted at `/overlay` | Shared writable filesystem and service/configuration overrides | Preserve a consistent filesystem image plus a file-level configuration archive. Keep overlay whiteouts, opaque-directory semantics, ownership and extended attributes intact. A live raw copy is not a proven consistent restore image. |
| `UDISK`, mounted at `/mnt/UDISK` | Creality account/user state, calibration, files and installed custom software | Preserve the required trees below as a coherent private backup. An official OTA package does not reconstruct this data. |
| Controller NVM, EEPROM, RPMB, OTP/eFuses | State outside ordinary filesystem images | Preserve in place. Host partition backups do not cover these. Hardware-bound secrets and peripheral rollback need separate procedures. |

Keep the matched original hardware/firmware selectors. The helper's `mac` selector reads the `wifi_mac` object but can fall back to a file or generated value; see [identity details](identity-and-user-data.md). Do not use fallback success as an identity-integrity test.

## Persistent file map

Preserve directory trees, not an assumed exhaustive list of familiar filenames. File existence was inspected without collecting private account-file contents.

| Path / class | Dependency and preservation rule |
| --- | --- |
| `/mnt/UDISK/creality/userdata/` | Preserve the complete parent tree before cleanup, including unmapped files and recovery copies; the rows below identify known dependencies, not an exhaustive allowlist. Classify optional logs/media separately only after a verified private backup exists. |
| `/mnt/UDISK/creality/userdata/cloud/` | Account/cloud state. Observed `user_info.json` and `iotprint_info.json`; vendor binaries also reference session-related filenames. Preserve the complete directory privately. The exact credential schema and server-side binding were not validated. |
| `/mnt/UDISK/creality/userdata/config/` | Stock settings, compatibility/version state and calibration outside `printer.cfg`. Observed `system_config.json`, `system_version.json`, `device_structure_config.json`, `user_data_not_deleted.json`, `real_zmax.json`, `stepper_adjustment.json`, and camera settings. Preserve the whole directory, including recovery copies. |
| `/mnt/UDISK/creality/userdata/box/` | CFS/material settings and databases. Observed `material_box_config.json`, `material_box_info.json`, and `material_database.json`. Preserve together; their complete schema/migration rules remain unverified. |
| `/mnt/UDISK/machine_production_info` | Observed manufacturing-state **file**, not a directory. Preserve as opaque private data; its contents were not read. |
| `/mnt/UDISK/printer_data/config/` | Stock Klipper configuration and saved calibration. Preserve all includes and the `SAVE_CONFIG` block: mesh, PID, input shaping, offsets, cutter settings and device-address mappings where present. Never publish the actual auto-address UUID table. |
| `/mnt/UDISK/printer_data/database/` | Observed persistent API/database path. Preserve consistently with its service/configuration version, including associated database transaction files. Full contents/schema were not inspected. |
| `/mnt/UDISK/printer_data_mainline/config/`, installed OpenKlipper/native-screen/camera/accessory trees, `/mnt/UDISK/.system/` | Return to the user's custom setup. Preserve the complete installed paths, settings, startup selection and symlink targets as recorded by that installation. Do not hardcode a build-specific directory into a general installer. |
| G-code libraries, Creality history, user-selected external storage and symlink targets | Retain user files and preferences. Discover actual storage destinations; a directory archive that omits symlink targets can be incomplete. History and file metadata can be personal. |
| `/etc/config/`, `/etc/wifi/`, `/etc/dropbear/`, `/etc/shadow`, optional authorized-key files | Network access, Wi-Fi credentials, SSH server identity and local authentication. Preserve relevant writable state and permissions privately; do not replace it with the reference printer's files. |
| `/etc/rc.local`, `/etc/init.d/`, `/etc/rc.d/`, nginx and Moonraker overrides | Runtime ownership and stock/custom boot selection. Preserve exact originals. Restore a deliberate stock set or custom set; replaying all overrides defeats clean stock recovery. |
| `/etc/sysConfig/`, `/usr/share/cert/`, vendor configuration defaults | Distinguish files supplied by the matched official image from device-specific writable overrides. Firmware defaults can be reconstructed from that image; private overrides cannot be assumed disposable. Do not expose certificate/key contents. |

Stock code explicitly uses `real_zmax.json` for Z geometry and `stepper_adjustment.json` for Z alignment. Restoring only `printer.cfg` therefore misses calibration-related state. Stock camera/cloud startup also depends on factory `sn` and configuration environment selection; preserving account files alone does not guarantee working app/video integration.

## State outside eMMC and unsafe replay

The stock `bl24c16f` driver addresses a 2 KiB I²C EEPROM. Its helpers and `virtual_sdcard.py` use it for power-loss print-position state. No EEPROM read/write or direct hardware probe was performed. Do not automatically resume a stale interrupted print after switching firmware stacks or restoring backups.

Main/nozzle controllers, RS-485 motors, CFS and camera hardware have firmware/state beyond the host filesystem. The vendor startup/updater can interact with these. An A/B host rollback does not prove peripheral firmware rollback or preserve every device's NVM. Retain hardware in place and avoid forced peripheral updates until those contracts are mapped.

RAM paths, sockets, PID files and transient update markers must not be replayed as live state. Logs and media are optional recovery evidence, not a source of factory identity; handle them privately. Boot-update flags and auto-start hooks need explicit review rather than unconditional restoration.

## Existing backup coverage and remaining gates

The earlier verified backup covers the unpartitioned prefix, both boot/rootfs slots, redundant environments, `private`, `boot-resource`, `rvA/B`, `rv_data`, `rootfs_data`, and selected OpenKlipper/stock configuration trees. It contains the now-mapped factory records.

It is **not yet a complete rollback backup**: the file archive does not include the full Creality userdata/account tree, manufacturing-state file, full user storage, or stock API database; the selected partition set omitted `dsp0`; the prefix excludes the secondary GPT at disk end. Peripheral NVM/RPMB/OTP are not ordinary file backups. No account files were copied merely to investigate them.

Before any cleanup/repartitioning or a general installer:

1. Obtain a coherent, owner-controlled, off-device backup of all required storage classes, including the identified coverage gaps. Preserve permissions, links, transaction files and overlay metadata; verify it privately.
2. Establish a safe same-board restore procedure and recovery route before writing identity/partition/bootloader areas. Never clone device identity or account state to another printer.
3. Validate stock boot and model recognition, original network/SSH access, calibration loading, CFS, retained account binding and app/video behavior. Cloud-side binding and credential expiry can still require reauthentication.
4. Test actual restore from the preservation set, not merely successful boot with the original shared data still present. The earlier stock/custom switch proved the latter, not recovery after data loss.

## Evidence

The [baseline's E1–E3](README.md#evidence-and-provenance) remain applicable. Additional evidence is read-only live metadata, a private comparison against the existing pre-install backup, and offline inspection of official 1.1.8.0 files. No flashing, resets, service restarts, identity writes, account rebinds or EEPROM/RPMB operations were performed for this map.

For reproducibility, the inspected official `keybox` SHA-256 is `587924ba1b08052de96706480fec3ea4b5c4bd06faeeb757fbd8f56bcf9a0942`. ARM disassembly at `0x11924–0x11940` computes the primary offset; `0x11b5c–0x11b80` computes the mirror offset. Stock source paths `klippy/extras/{z_align,z_tilt,homing,bl24c16f,virtual_sdcard}.py` establish the cited calibration/EEPROM uses. Binary filename references establish candidates, not proof of every credential's contents or lifetime.
