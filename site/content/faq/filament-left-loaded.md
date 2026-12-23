# I forgot to unload filament before installing

First-time setup needs the filament path in the toolhead to be empty before it can calibrate the cutter. If filament is still loaded, you have two ways to clear it without reinstalling K2 Unlocked.

![First-time setup at cutter calibration](../images/touchscreen/first-run-calibration-cutter.png)

*Touchscreen demo.*

## Option 1. Try unloading from Fluidd or Mainsail

Open the printer’s IP address in a browser. Make sure Klipper is ready, the printer is idle, and your hands are clear of the toolhead.

You can select the loaded spool in the **Creality Filament System** panel and tap **Unload**, if the control is available.

![Fluidd dashboard showing the Unload button](../images/feature-web/fluidd-cfs.png)

![Mainsail dashboard showing the Unload button](../images/feature-web/mainsail-cfs.png)

*Simulated dashboards. Select the loaded spool to enable Unload.*

Or open **Console** and run:

```text
UNLOAD_FILAMENT
```

The unload routine heats the nozzle and homes the axes as needed. For CFS, wait for retraction. For an external spool, wait for the prompt to pull the released filament out from the feed side.

> [!NOTE]
> Until the cutter is calibrated, the routine cannot cut automatically. It may still succeed by retracting the heated filament. Running `CALIBRATE_CUT_POS` first won't solve this: it will stop with **filament is loaded - unload before calibrating**. If unloading fails or the strand won't release, use Option 2.

## Option 2. Clear the filament manually

If you have a K2 Plus, Creality documents manual cutter actuation in its [TC2854 troubleshooting instructions](https://forum.creality.com/t/k2-plus-error-code-correspondence-table/21167).

1. Make sure the printer is idle and the nozzle is cool. Release the motors before moving the toolhead.
2. Gently move the toolhead against the cutter push rod at the front-left until the blade engages. Don't strike the toolhead or force it against the pin.
3. Remove the cut strand from the filament path. The goal is to clear the printhead's filament detection switch, not to pull material out of a cold nozzle. If the strand comes free, withdraw it gently from the feed side. If you need to open the extruder, power off first:
    - **DXC2:** Follow [Phaetus's DXC2 K2 Plus instructions](https://wiki.phaetus.com/en/DXC-2/K2-Plus-adapt-Assembly) to open the removable front assembly and take out the loose cut strand.
    - **Stock extruder:** Follow [Creality's extruder disassembly and jam-clearing instructions](https://www.creality.com/blog/k2-series-jammed-filament) for your model to remove the strand.

For K2 Pro, use [Creality's K2 Pro troubleshooting instructions](https://store.creality.com/eu/blogs/tutorial/creality-k2-pro-error-codes); don't assume the K2 Plus's manual cutter movement applies. If you cannot identify the cutter or the filament is stuck, stop rather than forcing it.

## Continue first-time setup

After reassembling and powering on if necessary, verify the sensor from the Fluidd or Mainsail console:

```text
QUERY_FILAMENT_SENSOR SENSOR=filament_sensor
```

When it reports **filament not detected**, go back to the touchscreen and retry the blocked calibration. Let the wizard calibrate the cutter now that the filament path is clear.

If you prefer, you can also [return to stock Creality](../guides/16-switch-firmware.md) and use its **Filament → Retract** process before restarting K2 Unlocked.
