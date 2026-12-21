# Moonraker

Moonraker connects Fluidd and Mainsail to the printer. It serves the file list and print metadata and keeps browser clients in sync with Klipper. The printer’s web UI can load while the printer-control backend is still restarting.

## Files, previews, and recordings

Uploaded G-code is staged on the printer’s shared storage. Give the printer time to scan a new file before expecting thumbnails or filament details. The selected beta clears completed metadata requests so a valid cached result does not hold up later files. Files without compatible slicer metadata can still lack a thumbnail or mapping suggestions.

Moonraker also exposes the shared recording library. See [Time-lapse](../09-timelapse/overview.md) for how to record a print and find the result.

## When a client reports that the printer is unavailable

Check the Klipper status and error in your browser. If you are in setup, use [first-run recovery](../../faq/first-run-recovery.md). Compatible clients can request controls for approved K2 services through Moonraker. Use the touchscreen [software updater](../../guides/08-updates.md) for the reviewed package transaction.

[Fluidd](../05-fluidd/overview.md) · [Mainsail](../06-mainsail/overview.md) · [Keep settings and files](../../guides/10-storage.md)
