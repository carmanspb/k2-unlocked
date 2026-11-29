# Stock Creality firmware reference

Verified **2026-11-27** on a **K2 Plus**, model **F008**, board **CR0CN240319C13**, structure revision **0**, using official firmware **1.1.8.0**. Base K2, K2 Pro, and other board revisions need separate validation.

| Reference | Purpose |
| --- | --- |
| [Updates and recovery](updates-and-recovery.md) | Package format, A/B behavior, shared overlay, installation and rollback requirements |
| [Identity and user data](identity-and-user-data.md) | Factory selectors, secure storage, calibration, and backup boundaries |
| [Protected storage and rollback files](preservation-map.md) | Physical identity locations, required files, backup coverage and remaining restore tests |
| [Creality account and services](account-and-services.md) | Optional app/cloud support, service dependencies, and user-account distinctions |
| [Camera](camera.md) | Stock capture/local/cloud paths, ownership, replacement, and restart boundaries |

## Baseline and validation scope

The reference software uses Linux **5.4.61** and Klipper identifier **09faed31-dirty**. Moonraker reports API **1.0.5** and software version `?`; the API number does not identify an upstream Moonraker release. The connected CFS reported firmware **1.5.3**.

A controlled vendor update and stock/custom switch verified payload hashes, stock startup, MCU/CFS connectivity and preservation of the checked identity selectors and custom configuration. No motion, heating, printing, complete data-loss restore or end-to-end app/cloud acceptance was established by that validation. A working switch with shared data intact is not proof of recovery after data loss.

## Evidence and provenance

- **E1 — Official package:** [Creality Cloud K2 Plus catalog](https://www.crealitycloud.com/downloads/firmware/flagship-series/k2-plus), queried on the observation date. Latest matching release was 1.1.8.0. [Official image](https://file2-cdn.creality.com/file/f6cd77396fd708ed5f68bac33567fa35/CR0CN240110C10_R_202611020923_ota_img_V1.1.8.01.img), 145,660,416 bytes, SHA-256 `a5e846f71f89efae219be44c91a7f1f086c7cfed152d6cb4b079652af4d781e1`. The CDN filename ends in `1.1.8.01.img`; catalog name and embedded software version are **1.1.8.0**.
- **E2 — Official filesystem inspection:** files inside E1, particularly `sw-description`, `/sbin/swupdate_cmd.sh`, `/etc/init.d/{boot,klipper,klipper_mcu,mcu_update,app,webrtc}`, `/usr/bin/{get_sn_mac.sh,auto_uvc.sh}`, and `/etc/nginx/nginx.conf`. Paths in these references are printer filesystem paths.
- **E3 — Live validation:** boot selection, mounts, process inventory, stock/OpenKlipper API responses, written-payload hashes, checked identity/configuration hashes, and vendor update logs from the controlled stock installation and restoration. Raw evidence remains in private recovery storage; it is not part of this repository.
- **E4 — Manufacturer guidance:** [K2 series and CFS upgrade guide](https://www.creality.com/blog/k2-series-cfs-firmware-upgrade-guide), reviewed on the observation date. Instructions can change; consult the current guide before a user-facing procedure.
- **E5 — Existing OpenKlipper implementation:** [source snapshot `7b69e0b`](https://github.com/carmanspb/K2-OpenKlipper/tree/7b69e0b3549fb7d6618f6e97256e639cb5726632), especially `install.sh`, `switch-to-stock.sh`, `harkcam/start.sh`, and `harkcam/harkcam.py`. This is implementation evidence, not proof that every feature was retested during E3.

## Compatibility boundaries

The preservation map identifies factory-record locations for the reference platform. Hardware-bound storage, complete same-board restoration, app/cloud dependencies, failure recovery and boot-success behavior require separate qualification. Results for this board do not establish support for other K2 models or revisions.
