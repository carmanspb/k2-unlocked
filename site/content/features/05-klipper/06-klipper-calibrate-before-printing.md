# Calibrate before printing

If you select **Calibrate before printing** in OrcaSlicer, in Creality Print or on the touchscreen, Klipper measures the bed surface again for that print.

A [bed mesh](../03-touchscreen/13-touchscreen-bed-mesh-viewer.md) maps small differences in plate height. Klipper uses it to keep the gap between the nozzle and the plate consistent. [Homing](01-klipper-homing.md), setting the Z reference and any configured tilt correction are separate steps.

- **Checked** — If the saved `default` mesh covers the full bed and the file supplies usable print boundaries, Klipper probes the area around the parts plus a small margin. It uses that mesh for this job and keeps the saved mesh intact. Otherwise, it probes the full bed.
- **Unchecked** — Klipper loads the saved `default` mesh if it covers the full bed. If that mesh is missing or covers only part of the bed, Klipper probes the full bed.

[Print start](03-klipper-print-start.md)
