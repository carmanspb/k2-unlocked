# Review filament in Fluidd before starting

Open the uploaded G-code from **Jobs** and check that the file is the one you want to print. When material or color metadata is present, review the suggested CFS slot for each tool. Change any assignment that does not match the spool you intended.

If the metadata request fails, retry it or choose the slot manually when Fluidd requires a mapping. If you select an unloaded external spool, follow the load prompt before starting. A file that reports no filament or tool use can start without a CFS mapping.

[![Fluidd print dialog matching purple, red and green PLA to slots 1A, 1B and 1C](../../images/features/fluidd-print.png)](../../images/features/fluidd-print.png)

*Captured in Fluidd with simulated spool and file data. No job was started.*

[See the complete CFS workflow](../04-multicolor/overview.md).
