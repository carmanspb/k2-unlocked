# Print Watch

Before a print, the bed-debris check can catch a leftover object as the bed rises. During a print, a second model checks for signs that the job has gone wrong. They run on the printer using the full [chamber camera](../07-camera/overview.md) view. Turn each check on separately in **Settings → Features → Print Watch**.

| Before nozzle contact | While a job is printing |
| --- | --- |
| [![Touchscreen offering Retry homing after a bed-debris alert](../../images/touchscreen/bed-debris-latest.png)](01-print-watch-bed-debris.md) | [![Touchscreen paused with print recovery choices](../../images/touchscreen/failed-print-latest.png)](02-print-watch-failed-print.md) |

*Touchscreen screenshots use demonstration alerts.*

The CFS-based extrusion check is separate. It uses filament movement data on supported setups, not a camera model. See [what to check before resuming](../../guides/06-print-watch.md) if an alert interrupts a job.
