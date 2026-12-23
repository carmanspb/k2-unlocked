# Switch between K2 Unlocked and Creality

K2 Unlocked uses Creality’s existing method to choose which firmware starts.
Both systems stay installed: select K2 Unlocked or Creality, then restart the
printer. You do not need to reinstall either one.

Switching does not undo shared settings changes.

Make sure the printer is idle and all heaters are off. Connect over SSH as
`root` using the login for the firmware that is running.

## Switch from the touchscreen

While running K2 Unlocked, open **Settings → System → Boot firmware**. Tap **Creality** and wait for the setting to show **Creality**. It saves your choice without restarting. Then open **Restart → Reboot system**. Check that the confirmation names the firmware you selected before approving the reboot.

![System settings showing both Boot firmware choices and the Restart menu](../images/touchscreen/system.png)

![Reboot system confirmation showing the selected default boot firmware](../images/touchscreen/reboot-confirmation.png)

*Touchscreen demo captures. In the example the default is K2 Unlocked; check your own confirmation before rebooting.*

The touchscreen selector needs an idle printer and both firmware installations to be identifiable. If it stays unavailable, use SSH. Once you’re back in Creality, use the SSH method to switch to K2 Unlocked.

## Choose the default firmware

Open the selector from either installed system:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py
```

Choose **Creality stock** to return to Creality, or **K2 Unlocked** to use
K2 Unlocked. The menu marks the running firmware and the default. Press Enter
without choosing an entry to cancel.

After the selector confirms the new default, it offers two choices:

1. **Reboot now** — restart into the selected firmware.
2. **Reboot later** — keep the printer running and use that firmware on the next restart.

Enter `1` or `2`. Ctrl+C exits without rebooting; the new default stays saved.

Reconnect after startup. The selected firmware stays the default across later
restarts until you change it again. Its SSH login or network address may differ
from the other firmware.

## If the expected firmware is missing

Do not choose an entry shown as **Unknown**. Keep the printer running in the
working system and check that the expected firmware is still installed.
Switching cannot restore a firmware system that has been overwritten.

If Creality needs to be reinstalled, use the official firmware and flashing
instructions for your exact printer. For K2 Plus, see
[Creality's firmware flashing guide](https://wiki.creality.com/en/k2-flagship-series/k2-plus/firmware-flashing).
Recovery is not guaranteed in every failure case.

For a failed one-time K2 Unlocked installation, first use the return instructions
in [Install K2 Unlocked](../get-k2-unlocked/02-install.md#what-if-k2-unlocked-does-not-start).


After accepting K2 Unlocked as the default and rebooting normally, you can
[remove the installation downloads](../get-k2-unlocked/02-install.md#remove-installation-files).
Switching firmware does not remove those files automatically.
