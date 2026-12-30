# Why does Print Watch falsely detect bed debris or a failed print?

Print Watch can occasionally report bed debris (foreign objects) or a failed print when nothing is wrong. For example, chamber modifications or covers visible to the camera can look like an obstruction.

You don't have to restart the printer or cancel a healthy print to turn off a check.

## Turn off the check on the touchscreen

1. Open **Settings → Features → Print Watch**. Settings are normally available during a print or pause, even if they're not accessible from the alert itself.
2. Turn off the check that is triggering the false alert:
   - **Foreign object detection (Beta)** for bed debris during homing.
   - **Failed print detection (Alpha)** for a false print failure or spaghetti detection.

![Print Watch settings with independent detection switches](../images/features/print-watch-settings.png)

## If you can't access Settings, use Fluidd or Mainsail

1. Open Fluidd or Mainsail in your browser.
2. Open the menu in the top-right corner: the three dots in Fluidd or the power icon in Mainsail.
3. Under **Print controls**, turn off **Bed debris detection** or **Failed print detection**, as appropriate.

The setting takes effect without restarting Klipper or the printer.

## Continue homing or resume the print

Check that the bed is actually clear or that the print is healthy before continuing.

- If homing stopped, tap **Retry homing**. If bed debris was detected while starting a print, tap **Retry and continue**.
- If printing paused, tap **Continue print**.

The next homing attempt or resumed print runs with the selected check disabled. The other checks stay enabled. Monitor the printer while the affected check is off, and turn it back on when you're ready to use it again.

See [Respond to a Print Watch alert](../guides/03-print-watch.md) for help with a real obstruction or print failure.
