# Cartographer 3D support in Klipper

K2 Unlocked supports the optional Cartographer 3D V3 on native USB. The selected profiles refresh the scanner’s reference from nozzle contact before scanning. PRTouch remains the nozzle-contact probe, and the printer can still use its native automatic probing path.

The scanner measures from the coil position. Keep its X and Y offsets accurate so the printer scans the expected plate area without driving the nozzle past its usable travel. After applying the offset and calibrating, inspect the mesh on the touchscreen. The selected K2 Pro geometry still needs hardware validation.

[Cartographer 3D official documentation](https://docs.cartographer3d.com/) · [Install and set up a USB Cartographer](../../guides/12-cartographer.md)
