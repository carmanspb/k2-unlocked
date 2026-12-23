# Respond to a Print Watch alert

## The printer detected something on the bed

![Bed debris alert with Retry homing button](../images/touchscreen/bed-debris-latest.png)

Inspect the bed after motion stops. Clear the plate and tap **Retry homing** (or **Retry and continue** during print startup) when it's safe.

## The printer paused for a suspected print failure

![Print attention prompt with an option to continue, cancel, or exclude an object](../images/touchscreen/failed-print-latest.png)

Inspect the print. If it looks good, tap **Continue print**. Cancel if the job cannot continue safely. If **Exclude object** is available, you can remove the affected object from the print and continue printing the others.

## The printer paused because filament may not be extruding

![Filament may not be extruding alert with Cancel print and Continue print buttons](../images/touchscreen/no-extrusion-alert.png)

Print Watch detected insufficient filament movement during printing. Filament may still be loaded, but it may not be reaching the nozzle. Check the filament path, extruder and nozzle for a blockage. Correct the problem and confirm that filament feeds normally before tapping **Continue print**. If you cannot recover the print, tap **Cancel print**.

A spool that has actually run out is a different event. The filament sensor and CFS handle runout, not this Print Watch alert. See [filament change and recovery](../features/00-multicolor/03-multicolor-change-and-recovery.md).

*Screenshots show the touchscreen with demo data.*
