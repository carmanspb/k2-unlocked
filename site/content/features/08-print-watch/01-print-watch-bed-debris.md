# Check the bed for leftover prints

A finished part can still be on the plate when the next job starts. During a supported bed rise, **Foreign object detection** checks fresh frames before the nozzle touches the bed. It asks for a new frame after processing the previous one. Two consecutive qualifying frames are required before it asks Klipper to stop.

| 1. Enable the check | 2. Read the alert and retry |
| --- | --- |
| ![Print Watch settings with the separate bed-debris switch](../../images/features/print-watch-settings.png) | ![Bed-debris alert offering Retry homing](../../images/features/bed-debris-latest.png) |

*Touchscreen screenshots show the settings and a demonstration alert.*

If the rise stops for debris, wait until motion stops, clear the plate, and tap **Retry homing**. The model can miss low-contrast pieces or misread a reflective plate. Check the bed yourself even when the detector is on.

[How K2 homes](../03-klipper/01-klipper-homing.md) · [Respond to a Print Watch alert](../../guides/03-print-watch.md#bed-debris-detected)
