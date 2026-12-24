# Filament loading and unloading

K2 Klipper uses optimized routines for loading, unloading and changing filament. During a [multicolour print](../04-multicolor/04-multicolor-print.md), the toolhead lifts clear of the print, moves to the cutter and then parks over the waste chute at the back of the printer.

## Unloading to the CFS

1. **Retract and cut.** The printer heats the nozzle as needed. The extruder retracts 30 mm of filament before the toolhead presses the cutter lever.
2. **Shape the tip.** Over the waste chute, the extruder feeds the filament forward 2 mm and pulls it back 2 mm to shape the cut end.
3. **Rewind the spool.** The CFS pulls the filament back. Klipper checks that the printhead sensor is clear and the CFS has released the active slot.

## Loading from the CFS

1. **Feed the new filament.** The CFS feeds filament from the selected spool. Klipper checks that it has reached the printhead and that the CFS buffer is ready.
2. **Clear the previous material.** Once the nozzle is hot, the extruder advances the filament **63 mm** from the gears to the hotend. The [purge](#how-much-filament-gets-purged) that follows pushes the remaining material from the previous spool into the chute.
3. **Clean the nozzle.** For purges over 100 mm, Klipper splits the purge into equal portions. After each portion, the part cooling fan cools the extruded filament, the extruder retracts sharply and the toolhead passes over the scraper to release the waste. During a print, the head wipes the nozzle on the rear pad after the last portion, then returns to the print.

## Changing an external spool

The extruder releases the filament and waits for you to pull it out. To load the new spool, the toolhead parks over the chute while the nozzle heats up. Once the printhead sensor detects the filament you insert, the extruder takes over.

## How much filament gets purged?

For each tool change, Klipper first checks whether the slicer specified how much to flush into the chute. **Zero is a valid amount.** If the slicer left that amount unspecified and the G-code already purges on the wipe tower for this change, Klipper skips the chute flush. Otherwise, it looks up the flush volume for the outgoing and incoming filaments in the slicer’s flush matrix.

Klipper converts the slicer’s volume in mm³ to a length of 1.75 mm filament. At print start or when there’s no usable slicer value, Klipper uses the defaults in `cfs.cfg` based on what was last in the hotend and what’s loading next.

| Filament change | Chute purge |
| --- | ---: |
| Same CFS slot stayed loaded, or the external spool is confirmed at print start | 20 mm |
| Filament reloaded with the same material and colour | 25 mm |
| Same material, different colour | 70 mm |
| Different material, unknown material or colour, or an unconfirmed external spool | 110 mm |

After a restart, Klipper remembers which CFS slot stayed loaded. It treats the external spool as unconfirmed because you could have changed it by hand.

The **63 mm feed** is separate from the purge. If a newly loaded filament needs no chute purge, the extruder still primes the nozzle with **15 mm** at print temperature to get the filament flowing.

[Filament status and tool changes](../03-touchscreen/19-touchscreen-filament-change-progress.md) · [Automatic refill and recovery](../04-multicolor/05-multicolor-change-and-recovery.md)
