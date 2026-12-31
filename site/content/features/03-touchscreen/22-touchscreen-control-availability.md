# Controls when the printer is busy

The touchscreen adjusts individual controls as the printer works. While the CFS loads filament, for example, you can change the bed and chamber temperatures, but the printer controls the nozzle temperature.

During a print, you can [tune speed, flow and Z offset](11-touchscreen-live-print-tuning.md). Manual movement and calibration stay locked.

<div class="k2-image-gallery" markdown="block">

[![Move page explaining why manual motion is unavailable](../../images/features/move-printing.png)](../../images/features/move-printing.png)

[![Calibrate page with a print in progress](../../images/features/calibrate-printing.png)](../../images/features/calibrate-printing.png)

</div>

## What changes when a print pauses?

The controls you can use depend on why the print paused.

- **Manual pause** — You can [load or unload filament](10-touchscreen-cfs-support.md) before you resume. Once the head has parked and the printer confirms clearance, you can move it in X and Y. Z movement and homing stay locked.
- **[Failed print detected](../../guides/03-print-watch.md#print-needs-attention)** — You can continue, cancel or [skip the failed object](21-touchscreen-skip-print-objects.md) if the file supports it. Once the printer confirms clearance, you can use X and Y movement for inspection. Nozzle temperature and extrusion controls become available when filament service is safe.
- **[Filament may not be extruding](../../guides/03-print-watch.md#filament-may-not-be-extruding)** — You can adjust the nozzle temperature. Once the head is parked and the printer confirms clearance, you can move it along X and Y. Z movement and homing stay locked.

<div class="k2-image-gallery" markdown="block">

[![Failed print alert with the option to exclude an object](../../images/features/failed-print-latest.png)](../../images/features/failed-print-latest.png)

[![Filament warning with access to printer controls](../../images/features/no-extrusion-alert.png)](../../images/features/no-extrusion-alert.png)

</div>

If a Print Watch check keeps triggering false alerts and Settings is unavailable, see [how to turn it off from Fluidd or Mainsail](../../faq/12-print-watch-false-alerts.md).

## Connection loss

If the touchscreen loses contact with the printer, affected controls stay unavailable until the connection returns. If the touchscreen service disconnects, the screen tries to reconnect automatically.

<div class="k2-image-gallery" markdown="block">

[![Printer control connection warning](../../images/features/connection-lost.png)](../../images/features/connection-lost.png)

[![Touchscreen service reconnecting](../../images/features/touchscreen-reconnecting.png)](../../images/features/touchscreen-reconnecting.png)

</div>
