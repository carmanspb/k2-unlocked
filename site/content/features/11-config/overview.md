# Printer profiles and local tuning

K2 Unlocked selects model-specific settings for K2 Plus or K2 Pro. Those settings cover motion, homing, probe timing, and temperatures. Shared print routines use the bed, nozzle, and chamber targets in the job, then handle cleaning, Z reference, mesh, and filament preparation.

Keep machine-specific changes in the supplied local override file, `printer-overrides.cfg`, where the installed profile includes it. Copy your current configuration before changing anything. Avoid pasting a different model’s full configuration into your printer. Managed defaults and overrides serve different purposes, and a full firmware upgrade starts with fresh settings.

For installed hardware, use the matching [Cartographer](../../guides/12-cartographer.md), [DXC2](../01-touchscreen/26-touchscreen-dxc2-extruder-integration.md), or [FlowTech](../01-touchscreen/27-touchscreen-flowtech-hotend-integration.md) guide. Check the exact kit and printer model first.

[Klipper for the K2](../03-klipper/overview.md) · [Keep settings and files](../../guides/10-storage.md)
