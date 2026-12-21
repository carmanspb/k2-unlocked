# Set up a USB Cartographer probe

Use a Cartographer 3D probe running the firmware for its hardware revision and native USB. Check the [official Cartographer firmware guide](https://docs.cartographer3d.com/cartographer-probe/firmware/) before flashing or switching protocols. Confirm that your release supports your printer, probe, and mount. K2 Pro geometry in the Config source is a baseline that still requires hardware validation.

## Detect the probe and set its offset

1. Install the probe securely and connect its USB data cable. Use one connected probe with the packaged USB profile. The supported Platform creates `/dev/k2-cartographer` for that probe. If the touchscreen cannot detect it, check the cable and USB firmware before enabling scanning.
2. Open the **Cartographer** screen in hardware settings. Measure from the nozzle center to the center of the coil. Enter the signed X and Y offsets shown by that measurement. For example, a coil 21 mm in front of the nozzle on the supplied mount is Y −21 mm. Measure your own mount before using that value.
3. Apply the offsets on an idle printer. The touchscreen checks them and computes mesh bounds before restarting Klipper. An incorrect offset places the coil over the wrong part of the bed and can leave insufficient travel clearance at the mesh edges.

## Calibrate and inspect the mesh

Use the [first-run calibration screens](../features/01-touchscreen/25-touchscreen-first-run-setup-and-calibration.md) after mounting or moving the probe. Clear the bed and follow the touchscreen prompts. Open the [3D bed mesh viewer](../features/01-touchscreen/11-touchscreen-bed-mesh-viewer.md) after a scan to check that the mesh covers the expected area. Stop and review the mount position, probe detection, and offsets if calibration fails or coverage looks wrong.

[Cartographer touchscreen controls](../features/01-touchscreen/26-touchscreen-cartographer-integration.md) · [Owner guides](overview.md) · [First-run recovery](../faq/first-run-recovery.md)
