# K2 Klipper

K2 Klipper is based on the [Klipper](https://www.klipper3d.org/) `master` branch at commit [e6c3e65](https://github.com/Klipper3d/klipper/commit/e6c3e65fd583f2759f60dbec20a559e45d08fbd3), dated November 27, 2026.

It works with the K2’s original motor controllers, PRTouch nozzle sensor and Creality Filament System. The controllers keep their Creality firmware.

The [K2 printer profiles](../13-config/overview.md) build on Klipper’s existing homing, motion and print controls. Parts of the K2 hardware support, including motor control, PRTouch and CFS operation, also build on [Jacob10383’s work on Kalico](https://github.com/carmanspb/k2-unlocked-klipper/tree/develop/docs/K2-adaptation).

The pages below explain how those routines work on the K2 and where [K2 Klipper reduces CPU use](10-klipper-runtime.md) during printing.

## K2 features
