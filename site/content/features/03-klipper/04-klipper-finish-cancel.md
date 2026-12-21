# What happens when you finish or cancel a print

**Finish** and **Cancel** use different motion paths in the supplied profiles.

## When the print finishes

The printer waits for queued motion, ends Print Watch, and parks after making clearance. It turns off heaters and clears job settings. If unload after print is enabled and the selected profile has enough clearance, the nozzle stays hot for unloading after the file has finished.

## When you cancel

The printer cancels the job and stops monitoring. If Z is homed and can move safely, the bed lowers to make clearance while the head stays at its current XY position. Cleanup clears the mesh and pause state and resets heating, cooling, speed, and flow as applicable. Check that the interface reports the cancellation and that motion has stopped before reaching into the printer.

[How the next job starts](03-klipper-print-start.md) · [Export footage from an ended job](../09-timelapse/01-timelapse-export.md)
