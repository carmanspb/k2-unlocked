# System services

The [Platform](../02-platform/overview.md) gets Linux running on the K2. System services then put back the things you need to use the printer: network access, settings, print files, and the right interface.

- **K2 System** applies supported hardware and network changes and presents the [package update review](../13-package-feed/01-package-feed-review.md). Compatible web clients have narrower [service controls](../04-moonraker/02-moonraker-files-services.md).
- **K2 Data Layout** [restores managed folders and links](02-platform-storage-startup.md) at startup so the printer can find its shared G-code and recordings. It cannot recover a deleted file.
- **K2 Application Settings** fills in missing defaults for the installed model and preserves supported local settings during package updates.
- **K2 Network** brings up your saved connection. The default web interface is separate from [SSH access](../../guides/06-ssh.md).
- **Boot splash and cleanup** hand the display over to the touchscreen and clear a verified one-time boot request without replacing your saved default.

[Network, settings, and USB controls](01-platform-settings-controls.md) · [Recover a stalled first-run setup](../../faq/first-run-recovery.md)
