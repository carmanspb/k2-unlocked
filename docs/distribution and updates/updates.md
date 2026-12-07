# Software updates

**Status: Target architecture.** This specification defines intended update
behavior and recovery requirements.

## Update selection

| Update type | Delivery | Compatibility |
| --- | --- | --- |
| Compatible component or service update | Signed APK repository | Installed platform generation and approved package combination |
| Distribution major upgrade | Complete firmware image | Full Compatibility Check and matching hardware/platform release |

The update coordinator compares installed APK versions with the approved
distribution manifest and repository metadata. It reports the installed
and available versions, required companion updates and any full firmware
upgrade. It does not select arbitrary upstream versions or perform a
blanket Alpine upgrade.

Moonraker exposes the coordinator's update status and operations to
Mainsail, Fluidd and the touchscreen. All interfaces report the same
state and request the same serialized update operation.

## APK repository on the printer

The firmware installs the trusted public key at
`/etc/apk/keys/k2-unlocked.rsa.pub` and the Platform-major repository URL in
`/etc/apk/k2-unlocked.repositories`. The update coordinator must explicitly
select this repository rather than update Alpine repositories.

For an idle printer, the underlying package commands are:

```sh
apk --repositories-file /etc/apk/k2-unlocked.repositories update
apk --repositories-file /etc/apk/k2-unlocked.repositories upgrade
```

APK transaction-end triggers restart running services whose packages changed.
Stopped services stay stopped. Do not run raw package upgrades during a print;
the update coordinator's idle checks, maintenance lock, and health/recovery
gates are separate from APK and remain required before exposing an update button.

## Component update lifecycle

1. Require an idle printer and exclude concurrent printing or update
   operations during installation and activation.
2. Resolve the approved package transaction and verify compatibility,
   signatures, artifact digests, writable-layer capacity and recovery space.
3. Cache the verified packages needed for the update and recovery. Record
   recoverable package and configuration state before any changes.
4. Stop affected services in dependency order, install the approved APKs
   and apply explicit, versioned configuration migrations.
5. Restart affected services and verify package state, service readiness
   and the printer-control backend where affected.
6. Confirm success only after health checks pass; otherwise recover the
   previous compatible state.

APK manages package ownership and dependencies, not transactional
application recovery. The coordinator must prevent partially updated
combinations from becoming active. If recovery cannot be verified, leave
the machine in a safe maintenance state and report the required recovery.

## Major firmware upgrades

A distribution major version requires a fresh complete firmware
installation, not an APK upgrade across repository generations.

- Run Compatibility Check and validate the firmware against the printer's
  hardware and retained data.
- Preserve identity, account state, calibration and user data.
- Stage the matching kernel and root filesystem in the inactive slot.
- Validate boot and health before confirming activation.
- Use the new image's package inventory, public key and repository
  configuration. Keep the previous compatible slot for recovery.

## Recovery requirements

| Failure | Required recovery |
| --- | --- |
| Invalid package, insufficient space or failed dependency resolution | Reject before installation. |
| Interrupted installation or failed service health check | Resume or restore the previous approved package set and package database; verify completion before enabling normal operation. |
| Configuration migration failure | Restore the matching pre-update configuration snapshot. |
| Failed firmware activation | Recover the previous matching kernel/rootfs slot, subject to hardware and shared-state compatibility. |

A/B slots do not roll back shared storage. Do not overwrite factory
identity, credentials, saved calibration or user files through package
installation. Peripheral firmware is a separate update domain and cannot
be rolled back by changing host packages or slots.

Validate interrupted operations, service failures, package recovery,
storage exhaustion, configuration migration and slot fallback before
enabling production updates. See the [protected storage map](../stock-creality/preservation-map.md)
and [software distribution architecture](distribution.md).
