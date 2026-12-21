# Fluidd

Fluidd is a browser dashboard for K2 Unlocked. The K2 layout puts the chamber camera, print status, and CFS controls near one another on desktop and in the compact layout.

## Open Fluidd and check your spools

Open the printer’s IP address if Fluidd is the default dashboard. If Mainsail is the default, use port **4408** on builds that ship both interfaces. Set the default from **Settings → Features → WebUI** on the touchscreen.

The CFS card appears when Klipper reports CFS support. It shows connected units, slot colors, the external spool, and the spool at the nozzle. You can load or unload an eligible slot, refresh RFID on supported hardware, or edit a spool’s material and color.

## Review material before starting

Open the uploaded job and verify the suggested mapping for each filament. If metadata is incomplete, use the manual choices where available. Check any prompt to load the external spool before starting. Files that report no tool or filament use can start without a CFS mapping.

Use the chamber camera controls to turn on the light while checking the view. For uploaded settings or a Bridge key, open **Configuration → Configuration Files**.

[Print and map filament](../../guides/03-printing.md) · [Camera](../07-camera/overview.md) · [Creality Bridge](../10-creality-bridge/02-bridge.md)
