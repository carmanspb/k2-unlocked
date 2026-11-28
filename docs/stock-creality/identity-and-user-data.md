# Identity and user data

Scope and sources: [K2 Plus 1.1.8.0 baseline, E2–E3](README.md).

The [protected storage and rollback file map](preservation-map.md) records the physical identity store, persistent files, backup gaps, and remaining restore tests.

## Factory identity is an installation dependency

`/usr/bin/get_sn_mac.sh` reads factory fields through `/usr/bin/keybox`. Stock configuration and MCU selection depend on model, board, and structure revision. The cloud camera startup requires a valid device serial. Preserve original values; never generate a new identity to make an installer pass.

| Shell selector | Keybox field | Purpose / caveat |
| --- | --- | --- |
| `model` | `model` | Product selection; tested value `F008` |
| `board` | `board` | Board-specific configuration and firmware selection |
| `structure_version` | `struct_ver` | Hardware/configuration variant; helper defaults missing data to `0` |
| `sn` | `sn` | Helper expects 14 hexadecimal characters; used by stock WebRTC startup |
| `machine_sn` | `machine_sn` | Separate manufacturing serial; missing data is reported as `0` |
| `mac` | `wifi_mac` | **Use `mac`, not `wifi_mac`, as the shell selector** |
| `pcba_test`, `stress_test` | Same names | Factory-mode controls; preserve rather than enabling them |

The MAC helper can fall back to `/mnt/UDISK/macaddr.txt`, then a generated value. A successful `get_sn_mac.sh mac` result alone therefore does not prove that the factory MAC exists in secure storage. Likewise, defaulted structure/serial values can conceal missing fields. A future identity validator must distinguish original storage from helper fallbacks.

Offline analysis and a read-only live comparison now locate the observed factory records in raw eMMC starting at **6 MiB**, with mirrored 4 KiB copies in 8 KiB slots. This is outside the named partitions and is covered by the existing prefix backup. The storage map also lists `key_burned_flag`, which must be preserved. See the linked map for offsets and evidence. Hardware-bound secrets, RPMB/OTP relationships, and a safe restore procedure remain unverified. A partition named `private` is not a complete identity backup.

## Preservation boundaries

Keep these data classes distinct:

- Factory identity, secure objects, manufacturing flags, and board/panel selectors.
- Boot environment, bootloader, and recovery metadata.
- Stock configuration/calibration and K2 Unlocked configuration/calibration.
- User G-code, print history, network settings, SSH host keys, and preferences.
- Creality account binding and authentication material, which are separate from factory identity.

No distributable image should contain a reference printer's identity, account state, SSH keys, or calibration. Restoring another printer's raw `private`, environment, or userdata backup is not a migration strategy.

E3 backed up both kernel/rootfs pairs, `env`, `env-redund`, `private`, `boot-resource`, `rootfs_data`, `rvA`, `rvB`, `rv_data`, configurations/installations, and the full **36 MiB before the first partition**. That bootloader-region length is specific to the measured partition layout. A mounted filesystem's raw image is not automatically a consistent or fully tested restore artifact; retain a configuration archive and plan quiesced/offline recovery.

## What the test proved

Available checked identity-selector hashes and OpenKlipper configuration hashes were unchanged after stock installation and restoration. The stock configuration retained its `SAVE_CONFIG` block. Identity/account storage was not intentionally erased or replaced.

The optional probe using shell selector `wifi_mac` was unsupported and did not establish MAC preservation. No complete secure-storage restore, recovery after identity loss, account rebind, or indiscriminate userdata wipe was tested. Preserve original storage until its layout and restore procedure are understood.

## Required before a general installer

Complete the backup gaps and same-board restore tests in the preservation map; finish hardware-bound storage and fallback validation; verify stock model recognition, network identity, account binding, and recovery on each supported board. Keep raw backups and credentials outside Git. Publish only sanitized evidence and hashes of distributable artifacts.
