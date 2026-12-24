# K2 motion and calibration controls

The host checks controller readiness and protection before managed motion. Service moves for wiping, cutting, and purging follow the configured rear service corridor. The printer can stop a move when it reports a controller fault, then invalidate the affected position before it can be used again.

## Belt adjustment and resonance

K2 Plus can tighten loose belts and relax overtightened belts, adjusting one tensioner at a time. See the [belt tension calibration guide](../../guides/09-belt-tension.md). The selected Plus profile uses a 140 N target and 2% tolerance. Each correction settles and is measured again. The routine stops on a travel or calibration limit. K2 Pro does not expose this motorized belt adjustment through the selected profile.

Both models have a profile for the K2 accelerometer and input shaping. Follow the instructions on the touchscreen, with the printer idle and the chamber clear.

[Touchscreen calibration controls](../01-touchscreen/12-touchscreen-printer-calibration.md).
