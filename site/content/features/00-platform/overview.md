# K2 Platform

## What runs on the printer?

- The [Linux 6.18.66 LTS kernel](02-platform-kernel.md) lets the software talk to the hardware. It selects the right configuration for your K2 Plus or K2 Pro and handles the touchscreen, Wi-Fi, Ethernet and USB devices.
- [Alpine Linux 3.25.0](01-platform-overview.md) provides the tools and libraries the apps use. The ARMv7 build includes Python for Klipper and Moonraker, and nginx serves Fluidd and Mainsail when you open the printer’s address in your browser.

## How does it all fit in 300 MiB?

Alpine Linux and the bundled K2 apps fit in one of your printer’s **300 MiB firmware slots**, with room left for extra apps and tools.

The base system stays compressed and read-only in **SquashFS**. A writable **ext4** layer in the same slot holds installed packages and changes you make to system files. **OverlayFS** combines the two so you see one filesystem.

## Can I install more apps?

Yes. Each firmware build leaves at around **80 MiB free** in the writable layer for updates and extra packages. To check how much room you have now, [connect over SSH](../../guides/06-ssh.md) and run `df -h /`. The **Avail** column shows how much space is left for [Alpine’s APK package manager](01-platform-overview.md#package-management) to use.

Extra packages survive a reboot. If you [replace the firmware in that slot](../../guides/05-updates.md#full-firmware-upgrades), you’ll need to reinstall them.

## Will it work on my K2?

Before you install K2 Unlocked, [run the compatibility check](../../get-k2-unlocked/01-kernel-compatibility.md). It starts the kernel once on your printer and checks the hardware. Your current firmware stays the default.
