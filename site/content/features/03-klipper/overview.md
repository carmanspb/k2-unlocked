# Klipper for the K2

You can keep the K2's existing motor controllers, nozzle-contact probe, and CFS. K2 Unlocked adds the K2-specific support those parts need, plus print-start and cleanup routines that work with the [K2 printer profiles](../11-config/overview.md).

The first public beta builds on upstream Klipper commit [e6c3e65](https://github.com/Klipper3d/klipper/commit/e6c3e65fd583f2759f60dbec20a559e45d08fbd3). That commit identifies the upstream baseline, not the K2 package version shown on your printer.

- [Homing](01-klipper-homing.md) follows different Z preparation paths on the Plus and Pro. Both use the nozzle to establish the final Z reference.
- [Print start](03-klipper-print-start.md) and [finish or cancel](04-klipper-finish-cancel.md) handle the K2-specific heating, clearance, and nozzle service moves.
- [CFS loading and recovery](02-klipper-cfs.md) keeps track of connected units, the external spool, and the slots selected for the job. Start with [CFS and multicolour printing](../00-multicolor/overview.md) if you want to see the whole workflow.
- [Motion and calibration](05-klipper-motion-controls.md) includes K2 Plus belt adjustment and K2 input shaping. The optional [Cartographer 3D probe](07-klipper-cartographer.md) can scan the bed while retaining nozzle-contact referencing.
- [Host performance](06-klipper-runtime.md) explains changes to G-code streaming, movement parsing, pressure advance, and mesh calculations.
