# Software updates

K2 System checks two independent sources. The touchscreen displays the
results and asks K2 System to perform the selected operation.

| Available change | Action |
| --- | --- |
| Compatible new or updated K2 packages | Install the package plan and its required dependencies together. |
| Stable full firmware changes the exact Platform version, Alpine Linux, or kernel | Offer a [full firmware upgrade](../development/firmware-upgrades.md). |
| Stable full firmware refreshes packages without changing the Platform, Alpine, or kernel | Keep using the existing major-scoped package feed. |
| Firmware release channel set to Alpha | Consider alpha, beta and stable full firmware. |
| Firmware release channel set to Beta | Consider beta and stable full firmware. |
| Firmware release channel set to Stable | Consider stable full firmware only. |

K2 System offers the highest eligible strictly newer firmware. Changing your
firmware release channel does not change the installed APK repository.

Automatic updates apply only to packages. They are off by default; upgrades
preserve the existing preference. Firmware notifications remain
available when automatic package updates are off. A firmware upgrade
requires explicit confirmation.

## Package updates

On the printer, K2 System uses the signed [K2 repository](distribution.md#package-repository)
configured in `/etc/apk/k2-unlocked.repositories`. It can add newly offered
K2 packages and resolve dependencies. The update excludes unrelated Alpine
upgrades. APKs from one repository and release tag share one set of notes.

Use K2 System for installation so idle checks and the maintenance lock
apply even when the transaction restarts the touchscreen or K2 System
itself. Reconnect and check the result after a service restart.
Package updates preserve supported settings and archive managed configuration
files before replacing them.

## Firmware upgrades

K2 System downloads both release assets. The RAM updater backs up printer
and service settings, selects Creality for recovery and replaces the current
K2 slot. The new firmware uses its shipped defaults, merging supported hardware settings
and calibration and retaining basic preferences. After a healthy trial boot,
K2 System restores the original default slot. If an upgrade stops during RAM
maintenance, follow the on-screen power-cycle instruction and save the report
from UDISK if available.

See the [developer guide](../development/firmware-upgrades.md) for the
socket requests, write order, confirmation checks and failure diagnosis.
