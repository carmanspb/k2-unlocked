# Print Watch

Print Watch uses the chamber camera to check for bed debris and signs of a failed print. The camera checks run on the printer and can be enabled separately. In the selected beta, open **Settings → Features → Print Watch**.

## Check the bed before nozzle contact

Turn on **Foreign object detection (Beta)** where available. During a supported monitored rise, a qualifying sequence of frames can stop the bed before final contact. If you see a debris alert, clear the plate and use **Retry homing**. Use good chamber lighting and inspect the plate yourself. Reflective surfaces and low-contrast objects can be missed.

## Watch a print in progress

Turn on **Failed print detection (Alpha)**. If a second frame also suggests a failure, the printer can pause and ask what to do. Inspect the entire plate before choosing whether to continue, cancel, or exclude an object where supported. The camera model does not identify which object failed. K2 Pro detection performance still needs validation.

**Extrusion failure detection** uses a qualified CFS encoder instead of a camera model. If your hardware and build offer it, check the filament path when the printer reports that filament may not be extruding.

[Bed-debris alert](../01-touchscreen/28-touchscreen-bed-debris-detection.md) · [Failed-print alert](../01-touchscreen/29-touchscreen-failed-print-detection.md) · [Camera](../07-camera/overview.md) · [Time-lapse](../09-timelapse/overview.md)
