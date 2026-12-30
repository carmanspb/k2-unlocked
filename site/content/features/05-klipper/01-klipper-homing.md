# Homing

K2 Klipper uses custom homing routines optimized for the K2 Plus and K2 Pro. **Initial homing** establishes the nozzle’s position with one contact at the centre of the bed. At [print start](03-klipper-print-start.md), **precise Z homing** uses several readings on the heated bed to set the first-layer reference.

## Initial homing

1. **Lower the bed and home the head.** If the Z position is unknown, the bed moves down to the bottom switches while the toolhead homes Y, then X. The K2 Plus has two Z motors and two bottom switches. The K2 Pro has one of each.
2. **Clean the nozzle.** With the bed down, the toolhead moves to the back of the printer. It passes the nozzle across the scraper over the waste chute, then wipes the tip on the rear brush. The head stays at the back so the camera can see the whole plate.
3. **Raise the bed and clear loose filament.** At Z = 60 mm, the side fan runs at full speed to blow loose strands off the plate. The bed slows at Z = 25 mm. The fan returns to its previous speed at the end of the rise.
4. **Move to the centre.** If [bed debris detection](../10-print-watch/overview.md#bed-debris) is enabled, Print Watch checks the plate during the rise. Once the check clears, the toolhead moves to the centre of the bed. The fan sweep works independently of the camera check.
5. **Set the initial Z reference.** If the nozzle is still too hot, the printer waits for it to cool. The bed rises until PRTouch detects the nozzle touching the plate, then backs away slightly.

If K2 Klipper already knows Z, it can skip the trip to the bottom switches. Homing only X and Y skips nozzle cleaning and probing altogether.

## Precise Z homing at print start

The bed and nozzle change shape slightly as they heat up. K2 Klipper takes a fresh Z reference once the bed has reached its print temperature.

1. **Scrub the nozzle tip.** With automatic scrubbing enabled (the default), the toolhead moves from the waste chute to the scrub pad at the back of the build plate. PRTouch measures the pad height at its centre. K2 Klipper then lowers the nozzle **0.05 mm** below the contact point and moves it to the left end of the wipe area. The nozzle makes **three back-and-forth passes**, travelling **30 mm** each way on the K2 Plus and **14 mm** on the K2 Pro.
2. **Check bed tilt.** On the K2 Plus, K2 Klipper can adjust the two Z motors independently or reuse an existing tilt correction. The K2 Pro skips this step.
3. **Measure Z at the centre.** The toolhead returns to the centre of the bed. K2 Klipper looks for three PRTouch readings within **0.01 mm** of each other and uses the middle value. If the readings disagree, it can take up to ten measurements before stopping with an error.

On some reversible build plates, flipping the plate moves the scrub pad to the other side. In `[prtouch]`, set `scrub_pad_side` to `left` or `right` (the default) to match the installed plate. For a plate without a scrub pad, set `auto_scrub` to `False`.

To reduce vibration during contact measurements, K2 Klipper limits the heatbreak fan to **60%**. If it has to slow the fan down, it waits four seconds for it to settle. The extruder motor fan keeps running normally. If the side fan helped heat the chamber, it switches off after warmup.

Precise Z homing sets the reference at one point. [Calibrate before printing](06-klipper-calibrate-before-printing.md) controls whether K2 Klipper measures the bed surface again for the rest of the print area.

[Move controls](../03-touchscreen/07-touchscreen-head-and-bed-movement.md) · [Bed debris alerts](../../guides/03-print-watch.md#bed-debris-detected)

If bed debris detection stops homing on a clear plate, see [Print Watch false alerts](../../faq/12-print-watch-false-alerts.md).
