# Check a running print for failure

**Failed print detection** watches the full chamber view for signs of a failed print, such as loose strands where the part should be forming. It checks around layer starts and aims to check about every five seconds through longer layers. If a frame suggests a problem, a second fresh frame must confirm it before Print Watch requests a pause.

| 1. Enable failed-print detection | 2. Decide what to do after a pause |
| --- | --- |
| ![Print Watch settings with a separate failed-print switch](../../images/touchscreen/print-watch-settings.png) | ![Touchscreen recovery alert after a suspected print failure](../../images/touchscreen/failed-print-latest.png) |

*Touchscreen screenshots show the settings and a demonstration alert.*

Look at the plate before resuming. The model flags the job; it doesn't identify a specific failed object or reliably see every small strand. If the file supports it, [skip the affected object](../01-touchscreen/22-touchscreen-skip-print-objects.md); otherwise decide whether to resume or cancel.

**Extrusion failure detection** is separate and uses CFS filament movement, not the camera. If the printer reports a feed problem, [check the active spool and filament path](../00-multicolor/03-multicolor-change-and-recovery.md).

[Read the Print Watch owner guide](../../guides/06-print-watch.md).
