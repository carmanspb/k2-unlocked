# Pause, resume, cancel and finish

K2 Klipper builds on the existing pause, resume, cancel and end-of-print routines. The K2 optimizations reduce stringing as [the nozzle pulls away](#how-the-nozzle-pulls-away) and help it return to the saved print position after a pause.

## How the nozzle pulls away

To reduce stringing, the extruder first pulls back a little filament to relieve pressure in the nozzle. With enough room to move, the printer then separates the nozzle from the part in three steps.

1. The bed drops **0.4 mm** to clear the last layer.
2. The head moves diagonally, **5 mm on each axis**, to break the strand before it stretches across the print.
3. The bed drops the rest of the way to give the nozzle **10 mm of clearance**.

These are the defaults in the [K2 print macros](https://github.com/carmanspb/k2-unlocked-config/blob/develop/printer/klipper/macros.cfg). The initial drop, diagonal move and final drop each have their own speed setting. K2 Klipper limits the moves to the available travel.

## Pause and resume

On a normal pause, K2 Klipper saves the print position, nozzle target and fan speeds. It retracts **2 mm** of filament and lowers the nozzle target to at most **140 °C**. The nozzle [pulls away from the part](#how-the-nozzle-pulls-away) before the head parks. K2 Klipper then stops the part cooling and side fans.

When you resume, K2 Klipper checks that it still knows the axis positions and that the filament path is ready. It restores the nozzle temperature, primes and wipes the nozzle as needed, then restores the fans and returns to the saved position.

[Controls available during a pause](../03-touchscreen/22-touchscreen-control-availability.md) · [Filament recovery](../04-multicolor/05-multicolor-change-and-recovery.md)

## Stop or cancel

The [Stop button on the touchscreen](../03-touchscreen/20-touchscreen-print-controls.md) cancels the job. K2 Klipper turns off the heaters immediately. If the printer was still printing and the nozzle is hot enough, it retracts **3 mm** before [pulling away from the part](#how-the-nozzle-pulls-away). If the job was already paused, it skips the second retraction and separation.

With enough clearance, the head parks over the waste chute and the printer wipes the nozzle if it’s still hot. Otherwise, the head stays at its current X and Y position and the bed lowers as far as needed within its travel limits.

## When the print finishes

K2 Klipper waits for the last moves to finish, retracts **2 mm** while the nozzle is hot and [pulls the nozzle away to break the strand](#how-the-nozzle-pulls-away). With enough clearance, the head parks over the waste chute before the bed lowers further.

If automatic CFS unloading is enabled and there’s room for the operation, the nozzle stays hot while the printer [cuts and unloads the filament](02-klipper-cfs.md). Otherwise, the printer turns off the heaters and wipes the nozzle if it’s hot enough and the head can reach the wiper.
