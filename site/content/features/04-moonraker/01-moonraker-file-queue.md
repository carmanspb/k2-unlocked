# File previews and the metadata queue

When you upload a G-code file, Moonraker scans it for information the dashboard can show, such as a thumbnail, estimated time, and filament details. The K2 change removes a request from the queue once its cached metadata is known to be valid. That lets later uploads move through instead of waiting behind repeated work on the finished request.

If an upload appears but its preview is blank, allow time for the scan and check that the slicer included the expected metadata. A file without color or object data may still require manual spool selection and may not expose object skipping.

See where that metadata is used in [Fluidd](../05-fluidd/02-fluidd-print-dialog.md) and [Mainsail](../06-mainsail/02-mainsail-print-dialog.md).
