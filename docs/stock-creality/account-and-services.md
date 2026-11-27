# Creality account and services

Scope and sources: [K2 Plus 1.1.8.0 baseline, E2–E5](README.md).

This reference describes account-related behavior and generic field names only. Actual account values, bindings, pairing/QR codes, tokens, and account files must remain outside repository content, PRs, and artifacts under the [documentation privacy policy](../development/documentation-privacy.md).

## Account support and operating-system users

The planned **Creality account support** toggle concerns the user's app/cloud connection and printer binding. It must not erase factory identity or imply a factory reset. Disabling compatibility and forgetting an account are separate actions.

A Creality Cloud account is also distinct from a Linux service user. No dedicated Linux account named `creality` has been established as a requirement. Several stock init scripts set `HOME=/root`; that is not a complete audit of runtime privilege. K2 Unlocked service UIDs/GIDs, required device access, and credential ownership remain design work.

Stock WebRTC reads `/mnt/UDISK/creality/userdata/config/system_config.json`, specifically `user_info.deploy_setting`, to select its environment. It obtains the device number from factory `sn`. This proves dependencies on account/configuration state and identity, **not** the complete credential schema. Preserve the relevant userdata tree during investigation; never commit its contents or log tokens/serials.

## Observed service groups

`/etc/init.d/app` launches the following as one procd-managed group. All were running during the stock-ready test:

| Binary | Established fact / development question |
| --- | --- |
| `master-server` | Present in stock app group; precise cloud/control dependency boundary needs tracing |
| `Monitor` | Present during automatic backend recovery; exact watchdog/restart ownership needs tracing |
| `upgrade-server` | Vendor update-related service; must not become a competing K2 Unlocked update authority |
| `display-server` | Vendor touchscreen process; relinquishes the panel to our native screen in OpenKlipper |
| `audio-server` | Stock audio-related binary; exact required interactions unverified |
| `wifi-server` | Stock Wi-Fi-related binary; do not assume it can be removed without testing networking |
| `app-server`, `web-server` | Stock application/web binaries; request ownership and dependencies remain to be mapped |

Printer services are separate: stock Klipper, Linux MCU helper, Moonraker, nginx, MCU initialization, and the [camera paths](camera.md). Stock nginx serves Fluidd on **4408** and proxies the API to Moonraker **7125**. The current OpenKlipper setup uses Moonraker **7126**; these are baseline implementation details, not permanent product APIs.

OpenKlipper's existing installer removes `master-server`, `Monitor`, and `upgrade-server` from the app launch list. Re-enabling the entire stock list enables more than account login. That installer choice is not proof of a minimal cloud-compatible service set.

## Intended K2 Unlocked contract — not implemented here

- Local printing, CFS, native touchscreen, Fluidd/Mainsail, and camera access should work without a Creality account.
- Provide an explicit optional compatibility group, backed by measured dependencies. Preserve binding when disabled; require a separate user action to forget it.
- Distinguish Creality Print LAN access from Creality Cloud/app access.
- Route supported upload, print, pause/resume/cancel, and status operations through one control owner. Retained vendor processes must not compete directly for MCUs, motion, camera devices, or update selection.
- Expose service-specific restarts through Moonraker and the interfaces. A camera or web restart should not restart Klipper. Fluidd and Mainsail are static frontends; normally their hosting server or browser is reloaded.

## Validation still required

Trace each binary's sockets, filesystem writes, credentials, supervisor behavior, and direct hardware/control access. Test compatibility on/off, reboot, retained binding, network reconnection, authenticated upload/control/status, camera playback, and update conflicts. E3 proved stock readiness and process presence; it did not prove app login, remote printing, or cloud video operation.
