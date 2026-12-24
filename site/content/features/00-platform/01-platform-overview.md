# What’s included in Alpine Linux?

K2 Unlocked uses Alpine Linux 3.25.0 as its base operating system. It provides the networking, tools, libraries, and service management needed by the printer applications, without a desktop environment.

## Package management

Alpine's APK package manager lets you install extra tools and [update supported K2 packages](../14-package-feed/overview.md). The base system's packages are pinned to tested versions, so routine package updates leave that foundation intact. Base-system upgrades arrive through [new firmware images](../../guides/05-updates.md#full-firmware-upgrades).

## Individual service control

You can control individual services from [Fluidd](../07-fluidd/overview.md), [Mainsail](../08-mainsail/overview.md) and the [touchscreen](../03-touchscreen/overview.md) without rebooting the printer. For example, if the camera feed stops, you can check the camera service and restart it from either web dashboard. On the touchscreen, you can restart Klipper under **System → Restart**.

[OpenRC](../01-platform-services/overview.md) starts services in the order they need. [Moonraker](../06-moonraker/02-moonraker-files-services.md) connects both web dashboards to the services you can control, while the touchscreen uses K2 System to apply hardware changes and restart Klipper.

## Remote access and file transfers

Dropbear provides password-authenticated [SSH access](../../guides/06-ssh.md) for administration and troubleshooting. SFTP and modern SCP clients can transfer files over the same connection.

The SFTP helper runs only during file transfers, without a separate background service or listening port.

## Wi-Fi and Ethernet

Wi-Fi authentication, DHCP, DNS tools, and network diagnostics provide the software needed to [connect through wireless or wired networks](../03-touchscreen/25-touchscreen-network-settings.md). Connection settings are stored on the printer rather than included in generic downloadable images.

## Time synchronization and time zones

Chrony keeps the system clock synchronized when a time source is available. The included time-zone database supports [local time for the interface and timestamps](../03-touchscreen/37-touchscreen-system-information.md#time-zone).

## Ready-to-use application dependencies

Python 3.14 and prepared [Klipper](../05-klipper/overview.md) and [Moonraker](../06-moonraker/overview.md) environments supply the dependencies those applications need. Native libraries and media tools, including FFmpeg, support camera processing and other firmware components.

These dependencies are prepared during the build, avoiding compilation on the printer.

## Web interface hosting

nginx serves the web interfaces and routes requests to printer services. The assembled firmware supplies [Fluidd](../07-fluidd/overview.md), [Mainsail](../08-mainsail/overview.md), and their configuration on top of this base.

## Everyday administration tools

Tools such as nano, wget, zip, and unzip make it easier to edit files, download resources, and collect reports. Filesystem, USB, process, and network utilities support troubleshooting directly on the printer.

## Separate application accounts

Klipper, Moonraker, the touchscreen, camera, and Creality Bridge run under separate service accounts. Each receives access to the devices and files it needs, while root remains available for administration.

## Persistent settings and bounded logs

A read-only system base is combined with [writable storage for settings and application data](../01-platform-services/overview.md). Temporary system logs use a limited RAM workspace with rotation, reducing persistent writes and preventing uncontrolled log growth.

Klipper and Moonraker retain their own logs on persistent storage. RAM-backed system logs are cleared on reboot.
