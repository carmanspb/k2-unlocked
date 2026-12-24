# I forgot to unload filament before installing

First-time setup needs the filament path in the toolhead to be empty before it can calibrate the cutter. If filament is still loaded, you have two ways to clear it without reinstalling K2 Unlocked.

![First-time setup at cutter calibration](../images/features/first-run-calibration-cutter.png)


## Option 1. Try unloading from Fluidd or Mainsail
1. Move the toolhead against the cutter push rod on the left side of toolhead rail until the blade engages. You do not need to strike the toolhead with all your force, just enough to cut the filament.
2. Open the printer’s IP address in a browser. Depends on your selection on previous setup steps you will see either Fluidd or Mainsail.
3. You can select the loaded spool in the **Creality Filament System** panel and tap **Unload**, if the control is available.

Fluidd and Mainsail CFS Widgets:

![Fluidd dashboard showing the Unload button](../images/features/fluidd-cfs.png) ![Mainsail dashboard showing the Unload button](../images/features/mainsail-cfs.png)


Or open **Console** and run:

```text
UNLOAD_FILAMENT
```

The unload routine heats the nozzle and homes the axes as needed. For CFS, wait for retraction. For an external spool, wait for the prompt to pull the released filament out from the feed side.

## Option 2. Clear the filament manually

1. Make sure the printer is idle and the nozzle is cool. Release the motors in Fluid Or Mainsail before moving the toolhead.
2. Move the toolhead against the cutter push rod on the left side of toolhead rail until the blade engages. You do not need to strike the toolhead with all your force, just enough to cut the filament.
3. Move the filament away from filament detection switch:
    - **DXC2:** Open the removable front assembly, take out PTFE tube and cut the filament.Assemble back.
    - **Stock extruder:** Follow **Remove the extruder shell** section of [Creality's extruder disassembly and jam-clearing instructions](https://www.creality.com/blog/k2-series-jammed-filament). After that cut the excess of filament to clear the filament detection switch.


## Continue first-time setup

After reassembling and powering on if necessary, verify the sensor from the Fluidd or Mainsail console:

```text
QUERY_FILAMENT_SENSOR SENSOR=filament_sensor
```

When it reports **filament not detected**, go back to the touchscreen and retry the blocked calibration. Let the wizard calibrate the cutter now that the filament path is clear.

If you prefer, you can also [return to stock Creality](../guides/10-switch-firmware.md) via SSH and use its **Filament → Retract** process before restarting K2 Unlocked.
