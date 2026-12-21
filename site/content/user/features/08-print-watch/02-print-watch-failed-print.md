# How Print Watch checks a running print

Enable **Failed print detection (Alpha)** under **Settings → Features → Print Watch** if the release offers it. The selected model checks the chamber view at layer starts and uses timed checks when layer information is unavailable. A possible failure prompts a second fresh check before Print Watch asks Klipper to pause the active job.

Inspect the actual print. Continue only if it is safe, cancel the job if necessary, or exclude an affected object when the file supports it. The model does not show which object failed. Small dark fragments can be missed, and K2 Pro detection performance is unverified.

**Extrusion failure detection** is a separate check that requires qualified CFS encoder data. A filament-shortfall alert calls for inspecting the selected spool and filament path.
