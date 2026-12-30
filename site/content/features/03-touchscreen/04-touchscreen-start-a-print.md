# Start a print

**Using a file sliced for stock firmware?** [Set up your slicer](../../guides/02-slicer-setup.md) and reslice the model before selecting it.

After you [choose the file](01-touchscreen-print-files-and-previews.md), the preview shows **Calibrate before printing**. Check this box to have the printer measure the height of the build plate at several points before this print. Klipper uses those measurements to adjust the nozzle height as it moves across the first layer.

Leave it unchecked to reuse the saved bed mesh. If there’s no suitable mesh, the printer still probes the full bed.

[How Klipper decides which part of the bed to probe](../05-klipper/06-klipper-calibrate-before-printing.md)

Tap **Start printing** to review the [filament mapping](03-touchscreen-material-aware-filament-mapping.md). Once the assignments are correct and the plate is clear, tap **Start print**.

Home opens as the job starts. Watch the status message there to see what the printer is doing before the first layer. Once printing begins, the same screen shows [live progress](05-touchscreen-live-print-status.md).

<div class="k2-image-gallery" markdown="block">

[![File preview with the calibration option and Start printing button](../../images/features/file.png)](../../images/features/file.png)

[![Home showing a print starting](../../images/features/print-starting.png)](../../images/features/print-starting.png)

</div>

[What Klipper does before the first layer](../05-klipper/03-klipper-print-start.md)
