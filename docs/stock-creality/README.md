# Stock Creality firmware reference

Verified **2026-11-27** on a **K2 Plus**, model **F008**, board **CR0CN240319C13**, structure revision **0**, using official firmware **1.1.8.0**. Base K2, K2 Pro, and other board revisions need separate validation.

| Reference | Purpose |
| --- | --- |
| [Updates and recovery](updates-and-recovery.md) | Package format, A/B behavior, shared overlay, installation and rollback requirements |
| [Identity and user data](identity-and-user-data.md) | Factory selectors, secure storage, calibration, and backup boundaries |
| [Protected storage and rollback files](preservation-map.md) | Physical identity locations, required files, backup coverage and remaining restore tests |
| [Creality account and services](account-and-services.md) | Optional app/cloud support, service dependencies, and user-account distinctions |
| [Camera](camera.md) | Stock capture/local/cloud paths, ownership, replacement, and restart boundaries |

## Verified baseline

Official 1.1.8.0 was installed into inactive B with the vendor updater. Archive/payload checks, on-printer transfer SHA-256, a vendor dry run, and independent hashes of the written kernel/rootfs passed. Stock booted from B and reached Klipper **ready**. Moonraker connected without failed components; all three MCUs connected, motor control reported ready, and the CFS reported connected, firmware **1.5.3**.

Stock kernel: **5.4.61**. Stock Klipper identifier: **09faed31-dirty**. Moonraker reports API **1.0.5** and software version `?`; the API number does not identify an upstream Moonraker release.

The original OpenKlipper setup was then restored on A: Klipper ready, native touchscreen connected, no failed Moonraker components, checked identity hashes unchanged, and OpenKlipper configuration hashes unchanged. Both slots now contain official 1.1.8.0 beneath the shared overlay. No motion, homing, heating, filament-change, or print test was run. Creality app/cloud operation and camera playback were not tested end to end.

## Evidence and provenance

- **E1 — Official package:** [Creality Cloud K2 Plus catalog](https://www.crealitycloud.com/downloads/firmware/flagship-series/k2-plus), queried on the observation date. Latest matching release was 1.1.8.0. [Official image](https://file2-cdn.creality.com/file/f6cd77396fd708ed5f68bac33567fa35/CR0CN240110C10_R_202611020923_ota_img_V1.1.8.01.img), 145,660,416 bytes, SHA-256 `a5e846f71f89efae219be44c91a7f1f086c7cfed152d6cb4b079652af4d781e1`. The CDN filename ends in `1.1.8.01.img`; catalog name and embedded software version are **1.1.8.0**.
- **E2 — Official filesystem inspection:** files inside E1, particularly `sw-description`, `/sbin/swupdate_cmd.sh`, `/etc/init.d/{boot,klipper,klipper_mcu,mcu_update,app,webrtc}`, `/usr/bin/{get_sn_mac.sh,auto_uvc.sh}`, and `/etc/nginx/nginx.conf`. Paths in these references are printer filesystem paths.
- **E3 — Live validation:** boot selection, mounts, process inventory, stock/OpenKlipper API responses, written-payload hashes, checked identity/configuration hashes, and vendor update logs from the controlled stock installation and restoration. Raw evidence remains in private recovery storage; it is not part of this repository.
- **E4 — Manufacturer guidance:** [K2 series and CFS upgrade guide](https://www.creality.com/blog/k2-series-cfs-firmware-upgrade-guide), reviewed on the observation date. Instructions can change; consult the current guide before a user-facing procedure.
- **E5 — Existing OpenKlipper implementation:** [source snapshot `7b69e0b`](https://github.com/carmanspb/K2-OpenKlipper/tree/7b69e0b3549fb7d6618f6e97256e639cb5726632), especially `install.sh`, `switch-to-stock.sh`, `harkcam/start.sh`, and `harkcam/harkcam.py`. This is implementation evidence, not proof that every feature was retested during E3.

## Remaining research

The factory-record area is now mapped for this reference platform; see the preservation map. Complete the protected-data backup and restore tests, map remaining hardware-bound storage, establish minimum app/cloud dependencies, exercise camera/cloud traffic, test failure recovery and boot-success handling, and validate additional K2 models. These are open development tasks, not completed compatibility guarantees.
