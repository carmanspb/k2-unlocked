# Print from the touchscreen or your browser

## Start a print

On **Home**, tap **Print a file**. Choose the file and inspect its preview. If the file uses multiple materials, check the filament mapping against the spools in your printer. Start the print when the bed is clear and you have checked the selected material and plate. Use the calibration option if your printer and file offer it and you need a fresh check.

During the print, Home shows progress and exposes pause, resume, and stop controls. Use [Skip print objects](../features/01-touchscreen/22-touchscreen-skip-print-objects.md) when the file contains separate object data and you want the other objects to continue. If you are unsure which object is affected, inspect the build plate before choosing.

## Load filament and use CFS

Open **Filament** to manage connected CFS units or the external spool. For an unrecognized spool, use **Add details** and save its material and color. Check any additional spools you inserted while the prompt was open. Offline CFS units are unavailable for new mappings.

[Automatic refill](../features/01-touchscreen/18-touchscreen-automatic-filament-refill.md) matches material and exact color code. Two spools that look similar can still have different codes. Verify the mapping before relying on refill during a long print.

## Use Fluidd or Mainsail

Open the printer’s address in a browser on the same network. The selected WebUI opens at the default address. Builds with both packaged interfaces expose Fluidd on port 4408 and Mainsail on port 4409. Read the [Fluidd](../features/05-fluidd/overview.md) and [Mainsail](../features/06-mainsail/overview.md) guides for their CFS and print dialogs. See [WebUI settings](../features/01-touchscreen/32-touchscreen-fluidd-and-mainsail.md) for the touchscreen selector. If you use Creality Print instead, follow [Bridge setup](../features/10-creality-bridge/02-bridge.md).

[Watch a print](05-monitoring.md) · [Owner guides](overview.md)
