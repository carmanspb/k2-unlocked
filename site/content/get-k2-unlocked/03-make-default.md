# Make K2 Unlocked the default

!!! abstract "At a glance"
    After a successful [one-time trial](02-install.md#step-3-try-k2-unlocked), make K2 Unlocked start on every reboot. Choose either the touchscreen or the SSH command. Neither option reinstalls the firmware or erases stock Creality.

Before you switch, finish any print, turn the heaters off, and let the printer cool. If you haven’t tried a real print yet, do that before changing the default.

## Option 1. On the touchscreen

While K2 Unlocked is running, open **Settings → System → Boot firmware** and select **K2 Unlocked**. Wait for the setting to show **K2 Unlocked**. Saving it leaves the printer running.

Restart when ready using **Settings → System → Restart → Reboot system**. The confirmation shows which firmware will start. If **Boot firmware** is unavailable, wait until the printer is idle and any update has finished. If it still isn’t available, use the SSH option.

## Option 2. Over SSH

Connect to the printer as root and open the firmware selector:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py
```

Choose the entry labeled **K2 Unlocked** (it may also show the version). The selector marks which firmware is running and which is the default. Don’t select a slot labeled **Unknown**.

After it confirms the new default, choose **1. Reboot now** or **2. Reboot later**. If you choose later, restart when ready; the saved default will still apply.

## Confirm the change

Check that the K2 Unlocked touchscreen starts again. Once it does, you can [remove the installation downloads](02-install.md#remove-installation-files).

Stock Creality is still installed. To switch back later, see [Switch between K2 Unlocked and Creality](../guides/16-switch-firmware.md).
