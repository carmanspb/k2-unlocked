# I forgot to unload filament before installing

If first-time setup stops because filament is still loaded, you don’t need to reinstall K2 Unlocked. Clear the filament from the toolhead, then go back to the touchscreen. The wizard checks the switch in the toolhead’s filament path. Removing a spool alone won’t clear it if a strand is still inside.

![First-time setup showing the cutter calibration stage](../images/touchscreen/first-run-calibration-cutter.png)

*Touchscreen demo: cutter calibration is one of the steps that needs an empty filament path.*

## Unload from Fluidd or Mainsail

Make sure the printer is idle and keep your hands clear: the unload routine can heat the nozzle and move the toolhead. Enter the printer’s IP address in a browser and wait for Klipper to be ready.

1. On the Fluidd or Mainsail dashboard, open the **Creality Filament System** panel.
2. Select the loaded CFS slot or **Spool holder**, then choose **Unload**. The button is enabled only when that source is reported as loaded and the filament controls are ready.

![Fluidd dashboard showing the Creality Filament System panel and Unload button](../images/feature-web/fluidd-cfs.png)

![Mainsail dashboard showing the Creality Filament System panel and Unload button](../images/feature-web/mainsail-cfs.png)

*Simulated dashboards. The screenshots show where to find Unload. Select the loaded source on your printer to enable it.*

If the panel isn’t available or doesn’t identify the loaded source, use **Console** instead, provided Klipper is ready and the printer is idle. Enter:

```text
UNLOAD_FILAMENT
```

- **CFS:** Wait for the CFS to retract the strand. If it can’t retract, stop and use the fallback below rather than repeatedly retrying.
- **External spool:** Wait until the printer releases the filament, parks the toolhead, and prompts you to pull it out. Pull gently from the feed side, not from underneath the nozzle. If it won’t come out easily, stop.

There’s no separate homing command in this sequence. Unload homes X and Y if needed and heats the nozzle as part of the routine. With no saved cutter position, unload skips the cut and attempts a heated retract. **Don’t run `CALIBRATE_CUT_POS` to fix that while filament is still loaded.** It refuses to calibrate until the toolhead switch is clear.

After unloading, you can check the switch from the same console:

```text
QUERY_FILAMENT_SENSOR SENSOR=filament_sensor
```

When the console reports **filament not detected**, return to the touchscreen and retry the blocked step. Let the wizard handle cutter calibration.

## If unload can’t clear the strand

If you’re still on a [one-time installation trial](../get-k2-unlocked/02-install.md), restart into stock Creality when the printer is idle and try its **Filament → Retract** procedure. If K2 Unlocked is already the default and the stock slot is still installed, [switch to Creality](../guides/16-switch-firmware.md) first.

Creality documents a manual cutter fallback for the **K2 Plus** in its [TC2854 troubleshooting guidance](https://forum.creality.com/t/k2-plus-error-code-correspondence-table/21167). Use it only with the machine idle, the nozzle cool and the motors released, and only if you can identify the cutter push rod. Gently bring the toolhead to the front-left cutter push rod and press against it to make the cut. Don’t push against powered motors, strike the toolhead, or touch the blade. Move your hands clear, then use stock **Retract**. The cut frees the strand **above** the blade so it can retract through the feed path; don’t try to pull nozzle residue out of a cold hotend. Stop if there’s resistance or if the sensor stays triggered. For a K2 Pro, use the [model-specific Creality guidance](https://store.creality.com/eu/blogs/tutorial/creality-k2-pro-error-codes); don’t assume the K2 Plus’s manual cutter procedure applies.
