# Switch between K2 Unlocked and Creality

Creality K2 printers have two firmware slots. As long as both firmware installations are intact, you can choose which one starts without reinstalling. Switching firmware does not restore a previous copy of shared settings.

## Switch from the touchscreen

While K2 Unlocked is running, open **Settings → System → Boot firmware**. Select **Creality** or **K2 Unlocked**. The highlighted choice is the firmware that will start next time. You do not have to reboot immediately.

![System settings with Creality selected as the default boot firmware](../images/touchscreen/boot-creality-selected.png)

When the printer is idle and you’re ready to switch, open **Restart → Reboot system**. The confirmation shows the selected default. Check it before tapping **Reboot system**.

![Reboot confirmation stating that the default boot firmware is Creality](../images/touchscreen/boot-creality-confirmation.png)

If the selector is waiting for the printer to become idle or for a software update, wait for it to finish. If it cannot identify both installations, use SSH to inspect the slots instead.

![Unavailable selector showing the error Expected one K2 Unlocked slot and one Creality slot](../images/touchscreen/boot-slot-unrecognized.png)

*Touchscreen simulator captures; no physical printer was switched.*

## Choose the default firmware over SSH {#choose-the-default-firmware}

This also works from stock Creality. With the printer idle and heaters off, [connect over SSH](11-ssh.md) as root using the credentials for the firmware that’s running.

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py
```

The selector lists slots **A** and **B**, their detected firmware, which one is **Running**, and which is the **Default**. Enter the letter for the firmware you want to make the default, or press Enter to cancel.

After it confirms the change, choose **1. Reboot now** or **2. Reboot later**. The new default stays saved either way.

If you’re already in stock Creality and the other slot is identified as K2 Unlocked, the menu can also offer **1  Boot K2 Unlocked once**. That is a trial boot, not a change to the default. Read the prompt to distinguish it from the reboot menu.

## If a slot shows Unknown {#if-the-expected-firmware-is-missing}

**Unknown** means the selector could not recognize the firmware. It does not mean the slot is empty, and it does not confirm that the slot can boot.

- **Running K2 Unlocked:** If you know for certain that the other slot contains Creality and it has booted successfully before, you can select its A/B letter in the SSH selector. I would not switch if you are unsure. The touchscreen cannot select an unidentified installation by name.
- **Running Creality:** If the other slot is unknown, don't make it the default. Start with a fresh full installation of the latest compatible K2 Unlocked release. Run the required [kernel compatibility check](../get-k2-unlocked/01-kernel-compatibility.md), then [install and boot K2 Unlocked once](../get-k2-unlocked/02-install.md). Only [make it the default](../get-k2-unlocked/03-make-default.md) after it works. This replaces the inactive slot.

Switching cannot bring back overwritten firmware. If stock Creality won’t boot, follow the [USB recovery instructions for your model](../get-k2-unlocked/01-kernel-compatibility.md#if-the-original-firmware-still-will-not-start).

If you’re still on a one-time K2 Unlocked trial and it didn’t start, see [installation recovery](../get-k2-unlocked/02-install.md#what-if-k2-unlocked-does-not-start).
