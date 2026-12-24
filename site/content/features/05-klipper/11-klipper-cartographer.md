# Cartographer 3D

K2 Klipper integrates the USB Cartographer 3D V3 probe into the [print start](03-klipper-print-start.md) and [bed mesh](../03-touchscreen/15-touchscreen-bed-probing.md) routines.

1. **Initial homing** — K2 Klipper uses the built-in PRTouch sensor for [Z homing](01-klipper-homing.md) by default, even with Cartographer enabled.
2. **Calibration** — Before each scan, Klipper uses a precise PRTouch nozzle contact measurement to calibrate Cartographer at the current temperature.
3. **Bed mesh** — Cartographer scans the plate without touching it. You can [view the mesh in 3D](../03-touchscreen/13-touchscreen-bed-mesh-viewer.md) or [manage saved meshes](../03-touchscreen/14-touchscreen-saved-bed-meshes.md) on the touchscreen.

If you already have a suitable mesh, the [Calibrate before printing](06-klipper-calibrate-before-printing.md) setting determines whether Klipper reuses it or runs a new scan.

[USB Cartographer installation and calibration](../../guides/08-cartographer.md) · [Touchscreen settings](../03-touchscreen/34-touchscreen-cartographer-integration.md) · [Cartographer documentation](https://docs.cartographer3d.com/)
