# CFS loading, mapping, and recovery

The K2 port tracks individual CFS units and slots, including slot details when a unit address changes. Up to four units and an external spool can appear in the interfaces. RFID read options depend on the driver and spool.

## Before a job

Check the material and color in every slot you plan to use. Load the required spool and wait for the interface to report that filament arrived. During unload, the driver checks that the path clears. If either operation fails, inspect the reported slot and filament path before trying again.

## When filament runs out

A matching spool can take over when automatic refill is enabled. The match uses material and exact color code. If a CFS unit disconnects mid-print, the job retains its tracked mapping. A missing slot does not become the external spool. Restore the correct filament path and wait until the printer reports readiness before resuming.

To see the same trip from the owner's side, start with [CFS and multicolour printing](../00-multicolor/overview.md).
