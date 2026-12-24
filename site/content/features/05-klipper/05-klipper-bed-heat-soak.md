# Bed heat soak

If the chamber heater is off or the chamber is already warm enough, K2 Klipper holds the heated bed at its first-layer temperature. This gives heat time to spread across the build plate before K2 Klipper measures Z.

| First-layer bed temperature | Heat soak |
| --- | --- |
| Up to and including 70 °C | 90 seconds |
| Above 70 °C | 5 minutes |

The timer starts once the bed temperature stabilises. If it drifts more than **2 °C** above or below target, the timer restarts once the temperature settles again. Nozzle cleaning can run during the soak.

After [bed-assisted chamber heating](04-klipper-chamber-heating.md), K2 Klipper waits for the bed temperature to stabilise and skips the timed soak.

The K2 Plus and K2 Pro [printer profiles](../13-config/overview.md) set the temperature threshold and both soak times in `[k2_print_warmup]`.

[Print start](03-klipper-print-start.md) · [Precise Z homing](01-klipper-homing.md#precise-z-homing-at-print-start)
