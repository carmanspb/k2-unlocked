# Software updates

K2 System checks two independent sources. The touchscreen displays the
results and asks K2 System to perform the selected operation.

| Available change | Action |
| --- | --- |
| Compatible new or updated K2 packages | Install the package plan and its required dependencies together. |
| Only the Platform minor or patch changed | Keep using the installed generation's package feed. |
| Newer firmware changes Alpine Linux, the kernel or the Platform major | Offer a [full firmware upgrade](../development/firmware-upgrades.md), even if no packages are available. |

Automatic updates apply only to packages. Firmware notifications remain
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
Package updates leave the active configuration in place.

## Firmware upgrades

K2 System downloads both release assets. The RAM updater backs up printer
and service settings, selects Creality for recovery and replaces the current
K2 slot. The new firmware starts with fresh settings. After a healthy trial
boot, K2 System restores the user's original default slot.

See the [developer guide](../development/firmware-upgrades.md) for the
socket requests, write order, confirmation checks and failure diagnosis.
