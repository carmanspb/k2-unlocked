# Recover when first run stalls

Start here if the touchscreen remains on an applying or reconnecting screen and you no longer see progress. Keep the printer idle while investigating.

## Tell a normal restart from a fault

Setup may restart Klipper once after applying hardware changes. Wait for the printer to reconnect before tapping through again. If the state does not advance, note the step and message shown on the screen.

![First-run wizard waiting for Klipper to reconnect](../images/touchscreen/first-run-reconnecting.png)

*Touchscreen simulator capture. Reconnecting can be normal during a restart.*

## Check the dashboard before restarting

Open the printer’s IP address through Fluidd or Mainsail. Inspect the Klipper status or error. If Klipper is still starting, wait. If it reports a configuration problem, resolve the named setting first. Keep the printer idle and use a restart control only if the resolved error calls for it. Never restart during printing or calibration.

![Fluidd Klippy Error panel with the Klipper message and restart options](../images/walkthroughs/fluidd-klipper-error.png)

*Fluidd, simulated configuration error. Read the red error message before choosing a restart action.*

![Mainsail Klipper error panel with the same example message and restart options](../images/walkthroughs/mainsail-klipper-error.png)

*Mainsail, simulated configuration error. The Klipper status panel shows the failure and provides logs.*

## Return to the touchscreen

Once Klipper reports ready, return to the wizard. If you see **Setup interrupted**, review already-applied settings and retry from the stage the wizard opens. Confirm success by completing the wizard and reaching Home. If it stalls again, keep the exact dashboard error and wizard step for support.

![Home screen after the setup wizard has closed](../images/touchscreen/idle.png)

*Touchscreen demo capture. Home is the expected destination after successful setup. This image is not the result of the same recovery sequence.*

The dashboard examples and touchscreen screens were captured separately. The **Setup interrupted** transition still needs a matched recovery capture.

[Recovery reference](../faq/first-run-recovery.md) · [All guides](overview.md)
