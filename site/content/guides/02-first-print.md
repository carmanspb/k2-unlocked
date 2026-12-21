# First setup through first print

Start at the first-run welcome screen after installing a compatible build. Leave the chamber and bed clear for setup and calibration.

## Connect and review your options

Continue from Welcome. Select your Wi-Fi network or tap **Skip** if you will configure networking later. In **Software features**, choose a web interface and turn on the features you want. The touchscreen checks availability before it enables each control. If the printer can’t connect, check the network selection or continue offline and set up networking later.

![First-run software choices with WebUI and available service switches](../images/touchscreen/first-run-features.png)

*Touchscreen demo capture. Choose your software before reviewing the hardware fitted to your printer.*

## Apply hardware choices and calibrate

On the installed hardware step, select only accessories that are physically fitted. Tap **Confirm**, check the chamber, then confirm the prompt. The wizard applies the choices and may restart Klipper once. Follow the calibration prompts. Check any failed measurement before you continue.

![First-run calibration screen showing the printer homing](../images/touchscreen/first-run-calibration-home.png)

*Touchscreen demo capture. The wizard reports which calibration step is running.*

If the screen stays on **Applying** or **Reconnecting** and progress stops, use [the stalled-wizard walkthrough](14-wizard-recovery.md) to check Klipper before repeating anything.

## Start and verify the first print

When setup completes and Home appears, tap **Print a file**, select a compatible sliced file, and check its preview. Confirm the spool and start the print. If the job requests several filaments, use [the multicolor walkthrough](04-multicolor.md).

![File preview with a model thumbnail and print controls](../images/touchscreen/file.png)

*Touchscreen demo capture. Check the filename and decide whether to run calibration.*

Check Home for the file name and advancing progress once printing starts. When it finishes, verify the outcome in the print history in [Fluidd or Mainsail](../features/01-touchscreen/32-touchscreen-fluidd-and-mainsail.md). The completion screen for this same demonstration job is still missing from the sequence.

![Touchscreen status history listing recent jobs and their recorded outcomes](../images/touchscreen/history.png)

*Touchscreen demo capture. Use history to verify the result of the job you just printed.*

[First-run reference](01-setup.md) · [All guides](overview.md)
