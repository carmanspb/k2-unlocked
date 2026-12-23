# First-time setup is stuck waiting for Klipper

After you confirm the hardware options, the wizard applies your settings and may restart Klipper. Seeing **Reconnecting** for a short time is normal.

![First-run wizard waiting for Klipper to reconnect](../images/touchscreen/first-run-reconnecting.png)

If setup stops progressing, keep the printer idle and open its IP address in Fluidd or Mainsail.

## Check the Klipper status

- **Klipper is starting:** Wait until it reports ready.
- **Klipper reports an error:** Read the error message. Fix the named configuration problem before restarting Klipper. If you're unsure, save the exact message and ask for help.
- **Klipper is ready:** Return to the touchscreen.

![Fluidd showing a Klippy error and restart controls](../images/walkthroughs/fluidd-klipper-error.png)

![Mainsail showing a Klipper error and restart controls](../images/walkthroughs/mainsail-klipper-error.png)

*Simulated browser examples showing a configuration error.*

If the problem is resolved but Klipper still needs a restart, use its restart control in Fluidd or Mainsail. Never restart during a print or calibration. Wait until Klipper reports ready, then return to the touchscreen.

If it displays **Setup interrupted**, review any settings it already applied and resume from the step it opens. If it stops again, keep the wizard’s screen and the exact Klipper error for [support](../home/Want-to-help.md). If the error is about loaded filament, see [I forgot to unload filament](filament-left-loaded.md).

[Return to first-time setup](../guides/01-setup.md)
