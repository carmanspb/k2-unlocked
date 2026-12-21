# What happens before the first layer

With the supplied K2 profile, the slicer passes bed, nozzle, and optional chamber targets into the start routine. The printer checks those targets and reads the job’s filament selection before starting.

1. Bed heating starts while the nozzle cools enough for contact probing. The chamber light turns on and the printer establishes any missing XY and Z references.
2. The printer finishes the configured warmup. Chamber heat assistance and bed soak depend on the supplied targets and profile.
3. It prepares the final Z reference and measures the bed mesh. The mesh path depends on whether the Cartographer profile is enabled. K2 Plus can perform its configured tilt correction before precise Z.
4. The nozzle heats to the print target. Print Watch monitoring starts after first-layer setup when the relevant checks are enabled.

Watch the status and console to tell warmup from a stopped operation. If the printer reports a probe, homing, or filament fault, resolve it before restarting the job.

[Map file filaments to CFS slots before starting](../00-multicolor/02-multicolor-print.md) · [What finish and cancel do](04-klipper-finish-cancel.md)
