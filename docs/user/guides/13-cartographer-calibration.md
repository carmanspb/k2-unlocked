# Set up Cartographer and inspect a mesh

Start with a mounted and wired Cartographer 3D probe running the correct native USB firmware. Follow the [probe prerequisites and official flashing guide](12-cartographer.md#detect-the-probe-and-set-its-offset). Check mount clearance and keep the bed clear.

## Verify detection and enter the measured offset

Open **Settings → Hardware → Cartographer** on a supported build. Confirm the probe is detected before enabling it. Measure from the nozzle center to the coil center, then enter the signed X and Y offsets for your mount. Left and front are negative. If the probe is missing, check the USB data cable and installed probe firmware before changing the offset.

![Cartographer settings screen with editable X and Y coil offsets](../images/touchscreen/cartographer-offsets.png)

*Touchscreen demo capture. The displayed values are examples. Use the measured offset for your mount.*

## Apply, calibrate, and inspect

Apply the change while idle and wait for Klipper to reconnect. Clear the bed and follow the [calibration steps](01-setup.md). Open the 3D mesh viewer and check that the mesh covers the expected plate area.

![Touchscreen displaying the 3D bed mesh after a scan](../images/touchscreen/mesh.png)

*Touchscreen demo capture. This shows where to inspect a mesh, not a qualification result for your mount.*

If the screen rejects the offsets or the mesh covers the wrong area, stop and review the mounting geometry, offset signs, and clearance before scanning again. A matched probe-detected, calibrated, and mesh-saved sequence still needs a capture. K2 Pro geometry still requires hardware validation.

[Cartographer setup reference](12-cartographer.md) · [All guides](overview.md)
