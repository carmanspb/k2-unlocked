# Calibrate before printing

A [bed mesh](../03-touchscreen/13-touchscreen-bed-mesh-viewer.md) maps small differences in plate height. Klipper uses it to keep the gap between the nozzle and the plate consistent. [Homing](01-klipper-homing.md), setting the Z reference and any configured tilt correction are separate steps.

Select **Calibrate before printing** in OrcaSlicer, in Creality Print or on the touchscreen to measure the bed surface again for that print. Clients that don't send a calibration selection may use the unchecked behavior.

> [!IMPORTANT]
> Configure the [Machine start G-code](../../guides/02-slicer-setup.md#machine-start-g-code) in OrcaSlicer or Creality Print according to the Slicer Setup Guide, then reslice. Without valid `PRINT_MIN` and `PRINT_MAX` values, the printer measures the full bed when **Calibrate before printing** is selected.

## Which area is measured?

| Saved full-bed mesh | Calibrate before printing | Result |
| --- | --- | --- |
| Missing or incomplete | Checked or unchecked | Measure the full bed. |
| Available | Unchecked | Load the saved full-bed mesh. |
| Available | Checked, with valid `PRINT_MIN` and `PRINT_MAX` defined in the slicer's machine start G-code | Measure the reachable print area plus a small margin. |
| Available | Checked, with missing or invalid `PRINT_MIN` or `PRINT_MAX` | Measure the full bed instead. |

The adaptive mesh replaces the active mesh for that print, rather than combining it with the saved full-bed mesh. It is temporary and does not replace the saved full-bed mesh.

Adaptive measurement works on K2 Plus and K2 Pro with PRTouch or Cartographer. It requires the corresponding package updates after v5.6.0. The slicer supplies the first-layer footprint, including skirts, brims, supports and prime towers. Custom extrusion outside that footprint is not covered; use full-bed calibration for those prints as described in the [adaptive bed mesh instructions](../../guides/02-slicer-setup.md#adaptive-bed-mesh).

[Print start](03-klipper-print-start.md)
