# Automatic belt tensioning

On the K2 Plus, K2 Klipper uses the original Creality tension sensors and motorized tensioners to tighten loose belts and loosen overtightened ones. The default target is **140 N per belt**. The K2 Pro uses manual belt adjustment.

## How much can the tensioners move?

Each tensioner has a motorized slider. The [K2 Plus profile](../13-config/01-config-model-profiles.md) limits the slider to **5 mm of total travel** from one end to the other. The controller reports its position in **0.01 mm** increments. A slider halfway along its travel has 2.5 mm available in either direction.

## How K2 Klipper measures and adjusts the belts

1. **Park the toolhead.** If Z is already homed, K2 Klipper lowers the bed to the bottom of its travel. It then homes X and Y, parks the head near the back at X = 225 mm, Y = 345 mm and switches off the X and Y motors so the belts can relax.
2. **Measure both belts.** K2 Klipper takes three readings from each Creality sensor, 120 ms apart. It uses the middle reading and the module’s stored calibration values for 140 N and 160 N to calculate the tension in newtons.
3. **Settle the belts.** The toolhead follows a diamond-shaped path, moving diagonally towards the front of the printer and back to the same parking position. K2 Klipper switches off the motors, waits 0.3 seconds and measures both belts again.
4. **Adjust one belt.** K2 Klipper starts with the belt furthest from 140 N. It checks the tension after each slider move and uses the change in tension to size the next move. The slider travels at most **0.5 mm** between sweeps. Within 6 N of the target, each move is limited to **0.05 mm**.
5. **Check both belts again.** K2 Klipper repeats the sweep and measures both belts at the same parking position. Calibration finishes when both belts stay within **137.2–142.8 N** (±2%) for two consecutive checks.

If a belt falls outside the automatic adjustment range of **110–180 N**, or the slider runs out of travel before reaching the target, the printer can ask for a manual adjustment.

[Run belt tension calibration](../../guides/09-belt-tension.md) · [When to adjust a belt manually](../../guides/09-belt-tension.md#if-it-tells-you-to-adjust-a-belt-manually)
