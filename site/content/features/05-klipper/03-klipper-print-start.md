# Print start

The K2 printer profiles use the temperatures from your sliced file and the [filament assignments](../04-multicolor/04-multicolor-print.md) for this job. Several steps overlap so the printer spends less time waiting for the heaters.

1. **Heat the bed and home the axes.** The chamber light comes on and the bed starts heating. If the nozzle is hot, it cools while the printer [homes any axes that need it](01-klipper-homing.md).
2. **Prepare the nozzle and bed.** The printer cleans the nozzle during warmup. Depending on the chamber temperature, K2 Klipper uses the bed to [help heat the chamber](04-klipper-chamber-heating.md) or runs a [bed heat soak](05-klipper-bed-heat-soak.md).
3. **Set the first-layer height.** Once the bed temperature is stable, the printer runs [precise Z homing](01-klipper-homing.md#precise-z-homing-at-print-start). On the K2 Plus, it can correct bed tilt first. K2 Klipper then uses the [Calibrate before printing](06-klipper-calibrate-before-printing.md) setting to decide whether to reuse a saved bed mesh or measure a new one.
4. **Heat the nozzle.** The head parks over the waste chute so any filament that oozes out as the nozzle heats lands there. Once the nozzle reaches print temperature, the printer starts the enabled [Print Watch](../10-print-watch/overview.md) checks and begins printing.

[Map file filaments to CFS slots before starting](../04-multicolor/04-multicolor-print.md) · [Pause, resume, cancel and finish](07-klipper-finish-cancel.md)

If a false bed debris or failed-print alert interrupts the job, see [Print Watch false alerts](../../faq/12-print-watch-false-alerts.md).
