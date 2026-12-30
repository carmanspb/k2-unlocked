# First-time setup

On your first boot into K2 Unlocked, the touchscreen opens the setup wizard. Have your Wi-Fi password ready if you need it. Clear the bed and leave the build plate fitted before calibration. Tap **Start setup**.

![Welcome to K2 Unlocked screen with the Start setup button](../images/features/first-run-latest.png)

## 1. Connect to your network

Choose your Wi-Fi network, enter its password, and continue. If Ethernet is already connected or you want to stay offline, use **Skip**. For browser access, find the printer’s IP address under **Settings → Network** after setup.

![Touchscreen wizard Wi-Fi selection](../images/features/first-run-network.png)

## 2. Choose your features

On **Choose your features**, select [**Fluidd**](../features/07-fluidd/overview.md) or [**Mainsail**](../features/08-mainsail/overview.md) under **WebUI**. This is what opens when you enter the printer’s IP address in a browser. Enable **SSH**, **Creality Bridge**, or **Time-lapse** only if you plan to use them. Bridge can be enabled here, but [Creality Cloud registration](04-registration.md) comes later. You can also [turn on SSH later](06-ssh.md).

![Choose your features with WebUI, SSH, Creality Bridge and Time-lapse options](../images/features/first-run-features.png)

On the next screen, review the experimental checks that your build offers. Tap **?** next to a check to see what it does. For the camera checks, see [Print Watch](../features/10-print-watch/overview.md). If a Print Watch check produces false alerts later, see [Print Watch false alerts](../faq/12-print-watch-false-alerts.md).

![Experimental features screen in the setup wizard](../images/features/first-run-experimental.png)

## 3. Tell the printer what you installed

For an unmodified printer, leave the hardware options off. For a modified printer, enable only the parts you fitted. Open [USB Cartographer setup](08-cartographer.md) before selecting Cartographer. See the separate notes for [DXC2](../features/03-touchscreen/35-touchscreen-dxc2-extruder-integration.md) and [Micro Swiss FlowTech](../features/03-touchscreen/36-touchscreen-flowtech-hotend-integration.md); unload filament when FlowTech calibration asks you to. Tap **Confirm** and check the bed and chamber before approving movement.

![Hardware screen with Cartographer, DXC2 extruder and Micro Swiss FlowTech Hotend](../images/features/first-run-hardware.png)

## 4. Let calibration finish

The wizard shows the current operation and marks the completed ones. Depending on your setup, expect homing, cutter and heater checks, nozzle PID, and input shaping. Follow the prompts on the printer and wait for each operation to finish.

![Wizard timeline while measuring input shaping](../images/features/first-run-calibration-input-shaping.png)

Wait while the wizard saves the settings and Klipper reconnects. If setup does not advance, see [First-time setup is stuck waiting for Klipper](../faq/06-first-run-recovery.md).


## 5. Prepare your first print {#5-you-are-almost-ready-for-your-first-print}

> [!IMPORTANT]
> **Before your first print**, [configure your slicer](../guides/02-slicer-setup.md) and reslice your model. Stock Creality G-code can fail on K2 Unlocked, even during a one-time trial.

Send the new file from your slicer or [start it from the touchscreen](../features/03-touchscreen/04-touchscreen-start-a-print.md).
