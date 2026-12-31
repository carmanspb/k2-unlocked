# K2 Signed package feed

K2 Unlocked delivers updates to the touchscreen, web dashboards, camera, printer configuration and other components as individual packages. A new camera feature or a touchscreen fix can reach the printer without a full firmware upgrade.

## Automatic dependency resolution

Each package specifies which other components and versions it needs. The feed combines those requirements and tests the installation before publication. On the printer, K2 System compares the available packages with the versions already installed and groups the required changes into one update.

For example, [K2 Print Watch](../10-print-watch/overview.md) and its two detection models are separate packages. If a Print Watch release needs a newer failed-print model, the updater includes it automatically. The bed debris model can stay at its current version if it still meets the requirements.

## Signed updates for Stable, Beta and Alpha

The installed [K2 Platform](../00-platform/overview.md) and its installed release channel determine which package feed the printer checks. Changing the firmware release channel preference does not change the package feed. Each channel has its own signed package repository. The printer verifies the package index with the K2 Unlocked public key before calculating which updates it can install.

## Version and release note preview on the touchscreen

**Settings → System → Software updates** shows the available package updates. **Review changes** lists the versions and release notes for each component, including any dependencies. One confirmation applies the complete set. K2 System checks the package list again before installation and stops if it differs from the reviewed list.

[![Package versions and release notes on the touchscreen](../../images/features/package-review.png)](../../images/features/package-review.png)

## Automatic updates while the printer is idle

The printer checks for new packages daily. With **Update packages automatically** enabled (off by default), K2 System waits until the printer is idle before installing them. If a print is in progress, the update stays pending and K2 System tries again later.

Automatic updates cover packages only. A change to the kernel, Alpine Linux, or the exact Platform version requires a separate [full firmware upgrade](../../guides/05-updates.md#full-firmware-upgrades).

[Package updates from the touchscreen or SSH](../../guides/05-updates.md#package-updates) · [K2 System services](../01-platform-services/overview.md)
