# How Print Watch checks for bed debris

Enable **Foreign object detection (Beta)** in **Settings → Features → Print Watch** on a supported build. During a monitored bed rise, Print Watch requests fresh chamber frames before final nozzle contact. Two qualifying frames are required before it asks Klipper to stop the rise.

If the printer reports debris, wait for motion to stop, clear the plate, and tap **Retry homing**. Use the chamber light and check the bed yourself. Low-contrast debris and reflective plates can be missed, and detection performance on K2 Pro is unverified.
