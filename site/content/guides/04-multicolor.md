# Send and finish a multicolor job

Start with a sliced job for your printer and compatible material loaded or ready to load in CFS. Use Fluidd, Mainsail, or the touchscreen to confirm the spool for each job filament.

## Send the file from the slicer

Select the correct printer and filament profiles in your slicer. Slice the plate. Send the file to the printer address or export the G-code and upload it through the web dashboard. Upload first so you can review the mapping before starting.

![Fluidd Jobs showing the uploaded example G-code file](../images/walkthroughs/fluidd-jobs.png)

*Fluidd, simulated file listing. Check the filename before opening the job.*

![Mainsail G-Code Files showing the same uploaded example file](../images/walkthroughs/mainsail-jobs.png)

*Mainsail, simulated file listing. Open the file to review the job before printing.*

## Match each job filament to a loaded spool

In the dashboard, check the CFS panel and confirm the material and color of the eligible slots. If a slot is empty, load a spool. If the printer doesn’t recognize it, enter the material and color. If you use the touchscreen, open the file preview and review the displayed mapping. Inspect each row before choosing **Start print**.

![Touchscreen filament mapping review showing job filaments and assigned slots](../images/touchscreen/mapping-review.png)

*Touchscreen demo capture. A suggested color match is a starting point. Check both material and the intended slot.*

If a required spool is missing or the metadata does not produce a usable suggestion, load the correct spool and assign the slot manually. If the external spool needs loading, follow the prompt before starting. Use the [Fluidd](../features/05-fluidd/overview.md) or [Mainsail](../features/06-mainsail/overview.md) feature guide for dashboard-specific behavior.

![Touchscreen showing CFS loading progress](../images/touchscreen/cfs-loading.png)

*Touchscreen demo capture. Wait for loading to finish before continuing.*

## Check progress and completion

After starting, confirm the job name and progress on Home or the dashboard. If the printer pauses for filament, resolve the displayed condition before resuming. When it finishes, check the print history in [Fluidd or Mainsail](../features/01-touchscreen/32-touchscreen-fluidd-and-mainsail.md) for the recorded outcome and inspect the finished part.

![Home during an active print showing live status](../images/touchscreen/home.png)

*Touchscreen demo capture. Home shows the active job and progress.*

The selected dashboard’s K2 mapping dialog and a completion capture from the same multicolor job still need to be captured.

![Touchscreen status history listing recent jobs and their recorded outcomes](../images/touchscreen/history.png)

*Touchscreen demo capture. Use history to verify the result of the job you just printed.*

[Printing and filament](03-printing.md) · [All guides](overview.md)
