# Set up USB Cartographer probe

## 1. Check the probe and connect it

Use the [Cartographer firmware instructions](https://docs.cartographer3d.com/cartographer-probe/firmware/) for your probe revision. Choose **USB**, not CAN. If the probe already runs the right USB firmware, you don’t need to flash it again.

Mount the probe securely, check that it clears the bed and toolhead travel, and connect one probe using a USB data cable. Confirm that your firmware release supports your model and configuration; K2 Pro mount geometry needs hardware verification.

## 2. Check detection and enter your offsets {#detect-the-probe-and-set-its-offset}

Open **Cartographer** on the first-time hardware screen or go to **Settings → Hardware → Cartographer**. If the probe isn’t detected, check that the cable carries data and that the probe runs USB firmware before enabling it.

Measure from the nozzle center to the center of the sensing coil. Enter the signed distance on each axis: **left is negative X** and **toward the front is negative Y**. For example, a coil centered left to right and 18 mm in front of the nozzle is **X 0, Y −18**. Use your own measurements, not the numbers on the screenshot. The offsets tell the printer where the coil is when it plans travel for a mesh.

![Cartographer touchscreen settings showing X and Y offset controls](../images/touchscreen/cartographer-offsets.png)

## 3. Apply, calibrate, and check the mesh

Apply the settings while idle, wait for Klipper to reconnect, then clear the bed and follow the calibration prompts. After a scan, inspect the [3D bed mesh](../features/01-touchscreen/13-touchscreen-bed-mesh-viewer.md). If the probe borrows clearance from the edge or the mesh covers the wrong area, stop and check the mount and both offset signs before trying again.

![Touchscreen showing the 3D bed mesh viewer](../images/touchscreen/mesh.png)

*Touchscreen demo captures; they don’t validate a particular mount or show the result of the same scan.*
