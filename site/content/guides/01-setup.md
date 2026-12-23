# First-time setup

On your first boot into K2 Unlocked, the touchscreen opens the setup wizard. Have your Wi-Fi password ready if you need it. Clear the bed and leave the build plate fitted before calibration.

## 1. Connect to your network

Choose your Wi-Fi network, enter its password, and continue. If Ethernet is already connected or you want to stay offline, use **Skip**. For browser access, find the printer’s IP address under **Settings → Network** after setup.

![Touchscreen wizard Wi-Fi selection](../images/touchscreen/first-run-network.png)

## 2. Choose your features

On **Choose your features**, select **Fluidd** or **Mainsail** under **WebUI**. This is what opens when you enter the printer’s IP address in a browser. Enable **SSH**, **Creality Bridge**, or **Time-lapse** only if you plan to use them. Bridge can be enabled here, but [Creality Cloud registration](07-registration.md) comes later. You can also [turn on SSH later](11-ssh.md).

![Choose your features with WebUI, SSH, Creality Bridge and Time-lapse options](../images/touchscreen/first-run-features.png)

On the next screen, review the experimental checks that your build offers. Tap **?** next to a check to see what it does. For the camera checks, see [Print Watch](../features/08-print-watch/overview.md).

![Experimental features screen in the setup wizard](../images/touchscreen/first-run-experimental.png)

## 3. Tell the printer what you installed

For an unmodified printer, leave the hardware options off. For a modified printer, enable only the parts you fitted. Open [USB Cartographer setup](12-cartographer.md) before selecting Cartographer. See the separate notes for [DXC2](../features/01-touchscreen/26-touchscreen-dxc2-extruder-integration.md) and [Micro Swiss FlowTech](../features/01-touchscreen/27-touchscreen-flowtech-hotend-integration.md); unload filament when FlowTech calibration asks you to. Tap **Confirm** and check the bed and chamber before approving movement.

![Hardware screen with Cartographer, DXC2 extruder and Micro Swiss FlowTech Hotend](../images/touchscreen/first-run-hardware.png)

## 4. Let calibration finish

The wizard shows the current operation and marks the completed ones. Depending on your setup, expect homing, cutter and heater checks, nozzle PID, and input shaping. Follow the prompts on the printer and wait for each operation to finish.

![Wizard timeline during homing](../images/touchscreen/first-run-calibration-home.png)

![Wizard timeline while measuring input shaping](../images/touchscreen/first-run-calibration-input-shaping.png)

![Wizard timeline during nozzle heater calibration](../images/touchscreen/first-run-calibration-nozzle-pid.png)

After saving, the wizard may restart Klipper and show **Reconnecting**. Wait for it to finish before tapping through again. If it doesn’t advance, check the exact error in **Fluidd** or **Mainsail** before restarting anything. Read the message before choosing **Restart Klipper**. The [first-run recovery guide](../faq/first-run-recovery.md) explains when to wait and when to restart.

![Fluidd showing a Klippy error and restart controls](../images/walkthroughs/fluidd-klipper-error.png)

![Mainsail showing a Klipper error and restart controls](../images/walkthroughs/mainsail-klipper-error.png)

*These browser examples show a simulated configuration error, not a normal restart.*

![First-run wizard waiting for Klipper to reconnect](../images/touchscreen/first-run-reconnecting.png)

## 5. Open the web interface

When Home appears, enter the printer’s IP address in your browser. Check that the dashboard reports Klipper ready. Then [set up your slicer](15-slicer-setup.md) and try a small print. If you’re on a one-time firmware trial, [make K2 Unlocked the default](../get-k2-unlocked/03-make-default.md) only after you’ve checked the features you need.

*Screenshots are from the touchscreen demo, not a live calibration.*
