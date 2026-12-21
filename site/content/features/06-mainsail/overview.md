# Mainsail

Mainsail is a browser dashboard with a K2 CFS panel and spool selection in the print dialog. Use it to manage jobs, watch the chamber, and inspect or edit printer files.

## Open Mainsail and check your spools

Open the printer’s IP address if Mainsail is the default dashboard. If Fluidd is the default, use port **4409** on builds that ship both interfaces. Choose the default from **Settings → Features → WebUI**.

The K2 CFS panel waits for Klipper to be ready. It shows connected units and the external spool. Check slot colors and material, refresh RFID when supported, or load and unload through the panel.

## Choose filament for a job

Review the proposed slots in the print dialog. When metadata cannot be read, choose the slots manually where the dialog offers it. Check any warning for missing material or an unloaded external spool. You can cancel the dialog while it reads metadata.

The K2 camera view includes chamber light control. For configuration files and Bridge key upload, open **Machine → Config Files**.

[Print and map filament](../../guides/03-printing.md) · [Camera](../07-camera/overview.md) · [Creality Bridge](../10-creality-bridge/02-bridge.md)
