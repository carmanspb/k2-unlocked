# K2 Moonraker

K2 Moonraker is based on [Moonraker](https://moonraker.readthedocs.io/) at commit [b559b9a](https://github.com/Arksine/moonraker/commit/b559b9a81161f958a43c2f527b6ad96f73310d5d), dated October 20, 2026.

K2 Moonraker relays commands from [K2 Fluidd](../07-fluidd/overview.md), [K2 Mainsail](../08-mainsail/overview.md) and the [K2 touchscreen](../03-touchscreen/overview.md) to [K2 Klipper](../05-klipper/overview.md) and sends printer status updates back to all three interfaces.

## Printer status updates

K2 Moonraker sends each queued update without shifting the remaining messages in memory. This reduces the work needed to send a burst of updates to a dashboard.

## G-code uploads and file previews

K2 Moonraker stages uploads on the printer’s shared storage. When a file’s cached preview and filament details are still valid, it clears the request immediately so the next file can be processed.

## Time-lapse recordings

K2 Moonraker makes the [K2 Time-lapse](../11-timelapse/overview.md) library available in both dashboards. The touchscreen and web interfaces share the same recordings.

## Host and service controls

K2 Moonraker passes restart and shutdown requests to K2 System. It also reports the status of [K2 system services](../01-platform-services/overview.md) and lets both dashboards control individual services.

## CPU use during printing and at idle

In the [K2 Unlocked vs. stock Creality comparison](../02-performance-comparisons/01-performance.md#test-scope) on a K2 Plus, Moonraker used **44.5% less CPU during printing** (2.91% vs. 5.24%) and **69% less at idle** (1.85% vs. 5.97%).
