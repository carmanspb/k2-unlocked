# Klipper for the K2

Klipper runs the print and translates your job into K2 motion, heating, probing, and filament operations. K2 Unlocked adapts it to the existing Creality controllers on the K2 Plus and K2 Pro.

The selected build starts from upstream Klipper commit [e6c3e65](https://github.com/Klipper3d/klipper/commit/e6c3e65fd583f2759f60dbec20a559e45d08fbd3). Git describes that commit as `v0.12.0-1330-ge6c3e65fd`. The K2 port adds the controller, probing, CFS, and print-workflow behavior described below.

## Home and calibrate

The K2 port checks that the motor controllers are ready and establishes the required axis references before Z homing. Nozzle-contact probing provides the Z reference. The Plus and Pro have different Z hardware and use separate preparation routines. If a home is interrupted, check the reported error and let the printer re-establish its position before resuming normal work.

The K2 Plus can expose automatic belt adjustment and Z tilt when the matching features are available. Use the [calibration screens](../01-touchscreen/10-touchscreen-printer-calibration.md) for these actions, or [set up a Cartographer](../../guides/12-cartographer.md) for USB bed scanning. Use the [mesh viewer](../01-touchscreen/11-touchscreen-bed-mesh-viewer.md) to inspect the result.

## Run a print with CFS

Klipper connects the CFS and external spool to the print workflow. Confirm the material mapping before starting a job. During a pause, follow the filament status and prompts before resuming. [Printing and filament](../../guides/03-printing.md) covers the normal controls and [Print Watch](../08-print-watch/overview.md) explains when a detection event can interrupt motion or pause a job.

[K2 printer profiles](../11-config/overview.md) · [First-run recovery](../../faq/first-run-recovery.md)
