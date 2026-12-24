# Bed-assisted chamber heating

On the K2 Plus and K2 Pro, chamber targets up to **40 °C** use ventilation only. If the slicer requests a higher temperature (up to **60 °C**) and the chamber is still below target, the bed helps the chamber heater warm the air.

1. **Circulate warm air.** The side fan runs at full speed. If the bed is above the halfway point, K2 Klipper lowers it to the middle of the chamber.
2. **Heat the chamber.** K2 Klipper temporarily sets the bed to **105 °C** or the first-layer bed temperature, whichever is higher. If the chamber fails to reach its target within 30 minutes, K2 Klipper turns off the heaters and stops print preparation.
3. **Return to the first-layer temperature.** Once the chamber reaches its target, the side fan switches off. K2 Klipper restores the bed temperature from the file and waits for it to stabilise before precise Z homing. There’s no additional timed [bed heat soak](05-klipper-bed-heat-soak.md).

The [printer profiles](../13-config/overview.md) set the temporary bed temperature and timeout in `[k2_print_warmup chamber_assist]`.

[Print start](03-klipper-print-start.md) · [Precise Z homing](01-klipper-homing.md#precise-z-homing-at-print-start)
