# 3. Make K2 Unlocked the default

!!! abstract "At a glance"
    After a successful [one-time trial](02-install.md#step-3-try-k2-unlocked), make K2 Unlocked start on every reboot. 
    Choose either the touchscreen or the SSH command. Neither option reinstalls the firmware or erases stock Creality.

## Option 1. On the touchscreen

Follow [Switch from the touchscreen](../guides/10-switch-firmware.md#switch-from-the-touchscreen) and choose **K2 Unlocked** as the default.

You are all set once the setting shows K2 Unlocked. No immediate reboot is needed.

## Option 2. Over SSH

Connect to the printer as root and open the firmware selector:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py
```

Choose the entry labeled **K2 Unlocked** (it may also show the version). The selector marks which firmware is running and which is the default.

> [!WARNING]
> If a slot is labeled **Unknown**, the script couldn’t identify the firmware in it. See [If a slot shows Unknown](../guides/10-switch-firmware.md#if-the-expected-firmware-is-missing) before changing the default.

After it confirms the new default, choose **1. Reboot now** or **2. Reboot later**. If you choose later, restart when ready.

## Confirm the change

Check that the K2 Unlocked touchscreen starts again. Once it does, you can [remove the installation downloads](02-install.md#remove-installation-files).

Stock Creality is still installed. To switch back later, see [Switch between K2 Unlocked and Creality](../guides/10-switch-firmware.md).
