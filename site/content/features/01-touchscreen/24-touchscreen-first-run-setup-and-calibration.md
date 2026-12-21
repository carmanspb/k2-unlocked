# First-run setup and calibration

The first time you start K2 Unlocked, the touchscreen walks you through network access, software choices, and calibration. Have your Wi-Fi details handy if you plan to use Wi-Fi. Check which hardware is fitted to your printer before you reach the hardware screen.

## Connect to your network

Choose a Wi-Fi network and enter its password, or tap **Skip** to continue to the software screen.

![First-run welcome screen](../../images/touchscreen/first-run-latest.png)

![Wi-Fi selection during first run](../../images/touchscreen/first-run-network.png)

## Choose the software you want to use

Pick Fluidd or Mainsail for the printer's web interface. Review the switches as their checks finish. Use **Time-lapse** to record prints with the camera, and tap **?** beside a feature if you want to know what it does. If you enable Creality Bridge here, finish registration later in [Features](31-touchscreen-software-settings.md).

![Software choices during first run](../../images/touchscreen/first-run-features.png)

## Review experimental checks

The camera can check for [objects left on the bed](28-touchscreen-bed-debris-detection.md) or [signs of a failed print](29-touchscreen-failed-print-detection.md). **Extrusion failure detection** uses a qualified CFS encoder to check filament movement and can pause a job when it detects a sustained shortfall. The **?** buttons explain the individual checks.

![Experimental checks during first run](../../images/touchscreen/first-run-experimental.png)

## Confirm your hardware

Select the modifications you've fitted. Tap **Confirm**, check that the chamber is clear, then confirm the prompt. The wizard applies your choices together, with one Klipper restart if the hardware changes require it. If applying a change fails, check the current settings before retrying, since earlier changes in the batch may have taken effect.

![Hardware selection during first run](../../images/touchscreen/first-run-hardware.png)

![Applying first-run settings](../../images/touchscreen/first-run-applying.png)

## Follow the calibration steps

The timeline shows the current check and marks completed ones. The checks depend on the printer configuration. For example, Z alignment appears when it's configured. Follow the prompts and wait for the printer to finish each operation.

![Homing the axes](../../images/touchscreen/first-run-calibration-home.png)

![Calibrating the filament cutter](../../images/touchscreen/first-run-calibration-cutter.png)

![Calibrating the nozzle heater](../../images/touchscreen/first-run-calibration-nozzle-pid.png)

![Checking bed heating](../../images/touchscreen/first-run-calibration-bed-heat.png)

![Measuring for input shaping](../../images/touchscreen/first-run-calibration-input-shaping.png)

## Wait for the printer to reconnect

The wizard saves what it measured and waits for Klipper to restart. Review any failed checks before continuing.

![Saving the calibration settings](../../images/touchscreen/first-run-saving.png)

![Waiting for Klipper to reconnect](../../images/touchscreen/first-run-reconnecting.png)

[Set up and calibrate](../../guides/01-setup.md) · [Recover a stalled first run](../../faq/first-run-recovery.md)
