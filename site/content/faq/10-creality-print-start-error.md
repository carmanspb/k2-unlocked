# Why does Creality Print show Upload Failed (1000)?

Uploading the file and starting the print are separate steps. If the file appears on your printer, the upload succeeded. Error 1000 alone doesn’t tell you why the job didn’t start.

## Check your slicer setup

A stock Creality Print profile can generate `M8200` filament changes that K2 Unlocked rejects. Follow the [Slicer Setup Guide](../guides/02-slicer-setup.md) from the beginning, even if Creality Print already connects to your printer.

1. Keep your stock profile and save a separate copy for K2 Unlocked.
2. In **Printer settings → Basic information → Advanced**, turn on **Calculation of flush amount slice** (Creality Print 7.3.x), even if you use a CFS.
3. Apply the [Machine G-code settings](../guides/02-slicer-setup.md#step-2-passing-proper-values-to-print-routines). Leave **Change filament G-code** and the other fields listed there empty.
4. Save the profile, **reslice your model** and send the new file. Changing the profile leaves previously uploaded files unchanged.

## What if it still fails?

Open the newly exported `.gcode` file in a text editor and search for `M8200`. Ignore commands in comments (anything after a semicolon).

If you find an active `M8200` command, check that you selected your K2 Unlocked profile before slicing. Reapply the [slicer settings](../guides/02-slicer-setup.md) and reslice.

If the new file contains no active `M8200` commands and you still get the same error, [report an issue on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new/choose).
