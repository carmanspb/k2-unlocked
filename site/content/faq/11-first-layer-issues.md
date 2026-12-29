# Why is my first layer too close to or too far from the bed?

If the nozzle is too close to the bed, filament can smear or fail to extrude. If it's too far away, the lines may not stick together or adhere to the plate. Start with a clean nozzle and plate, and complete the printer calibration before adjusting the Z offset.

## Adjust the first layer during a print

Open **Tune → Z offset** on the touchscreen. Raise or lower the nozzle in small steps (for example, 0.02 mm) while watching the first layer.

- **Positive** offset: increases the nozzle-to-bed distance.
- **Negative** offset: reduces the distance.

This is a temporary adjustment, not a calibration. It is retained during pause and resume. On v5.6.0, check the live offset before starting another print.

## Permanent Z offset

If several prints have the same first-layer error after calibration, you can set a permanent, printer-specific correction. In `printer-overrides.cfg` in the Klipper configuration files (accessible through Fluidd or Mainsail), add or update the `[prtouch]` section.

```ini
[prtouch]
z_offset: 0
```

The default is 0. Unlike the live Z offset, a **negative** PRTouch `z_offset` increases nozzle clearance and a **positive** value reduces it. Make small changes, restart Klipper while the printer is idle, and check another first-layer test. The Cartographer nozzle-contact reference (`CURRENT_XY=1`) is explicitly zero; this PRTouch setting does not change that reference.

OrcaSlicer also has a [printer-profile Z offset](../guides/02-slicer-setup.md#z-offset-in-orcaslicer) that adds to the exported G-code's Z coordinates. Use one correction for a given error. Do not apply the same offset in the slicer, live tuning and printer configuration.

## Thermal compensation

> [!NOTE]
> Full thermal compensation integration is included in releases after v5.6.0. See [Updating K2 Unlocked](../guides/05-updates.md).

The nozzle changes length as it heats. K2 Unlocked's updated precise Z homing establishes Klipper's thermal reference at the final nozzle contact, normally near 140°C. Klipper uses the actual measured extruder temperature, not the slicer target, to calculate the change in Z.

The planned defaults for K2 Plus and K2 Pro use Klipper's `[z_thermal_adjust]`:

| Hotend | `temp_coeff` (mm/°C) | Maximum correction |
| --- | --- | --- |
| Stock Creality | -0.0005 | ±0.10 mm |
| Micro Swiss FlowTech (optional profile) | 0.0 | ±0.10 mm |

The stock coefficient is a starting value, not a calibration for every printer. FlowTech uses zero because physical testing showed excessive correction with the previous test coefficient. With the stock value and a 140°C reference, heating to 220°C adds about 0.04 mm of nozzle clearance. A more negative coefficient adds more clearance as the temperature rises.

After updating, first test with the shipped defaults and no extra offsets. If the same correction is still needed at different print temperatures, tune the persistent machine offset separately. If the required correction changes with temperature, the thermal coefficient may need adjustment instead.

See the [Klipper thermal adjustment reference](https://www.klipper3d.org/Config_Reference.html#z_thermal_adjust) for the settings.
