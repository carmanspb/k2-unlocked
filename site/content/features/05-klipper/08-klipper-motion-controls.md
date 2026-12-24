# Motion and calibration

K2 Klipper checks the motor controllers before moving the head or bed. If a motor fault makes an axis position uncertain, the printer requires homing before that axis can move again.

- **Input shaping** uses the built-in accelerometer on the K2 Plus and K2 Pro to measure vibrations and reduce ringing in prints.
- **[Automatic belt tensioning](09-klipper-belt-tension.md)** on the K2 Plus tightens or loosens each belt and checks the tension after each adjustment.

[Move controls](../03-touchscreen/07-touchscreen-head-and-bed-movement.md) · [Touchscreen calibration](../03-touchscreen/12-touchscreen-printer-calibration.md)
