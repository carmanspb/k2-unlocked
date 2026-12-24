# Belt tension calibration

The K2 Plus has motorized belt tensioners. K2 Unlocked can tighten loose belts **and relax overtightened belts** to bring both back to the target. It measures and adjusts one tensioner at a time, moves the toolhead to settle the belts, then measures again.

This guide is for the K2 Plus. K2 Pro has manual belt adjustment, not this automatic calibration.

## Run the calibration

1. Finish any print, clear the bed and make sure the build plate is fitted. Keep your hands clear of the toolhead.
2. On the touchscreen, open **Printer controls → Calibrate → Belt tension**.

   ![Latest K2 Plus Calibrate screen with Belt tension button](../images/touchscreen/belt-tension-select.png)

3. Tap **Start calibration**.

   ![Confirmation asking you to check the clean bed and installed plate](../images/touchscreen/belt-tension-confirm.png)

   The printer homes X and Y, moves the toolhead and makes adjustments. Wait for the **Calibrating** indicator to finish.

   ![Calibrating indicator while belt adjustment is running](../images/touchscreen/belt-tension-progress.png)

The default target is **140 N for each belt**, with a 2% tolerance (137.2–142.8 N). The routine stops instead of forcing a tensioner beyond its travel or the supported automatic adjustment range of 110–180 N.

## If it tells you to adjust a belt manually

The message tells you which belt needs attention, the measured tension, and whether to tighten or loosen it. For example:

![Example of a belt X tensioner reaching its travel limit, with measured tension and manual adjustment direction](../images/touchscreen/belt-tension-manual.png)

The rear adjustment screws let you make a coarse correction. Follow Creality's [K2 Plus XY belt tensioning instructions](https://wiki.creality.com/en/k2-flagship-series/k2-plus/xy-belt-tensioning) to locate the correct screw and make the adjustment only after the printer has stopped.

- If the reported tension is **below** the target, tighten the indicated belt.
- If it is **above** the target, loosen the indicated belt.

Do not adjust the other belt unnecessarily or force the screw. Rerun **Belt tension** after adjusting. To check the measurements from Fluidd or Mainsail without running another adjustment, open Console and enter:

```text
BELT_TENSION_STATUS
```

If the message gives a command for just one axis, you can use it in Console instead of repeating both axes. Use the command shown on your printer, not the example values in the screenshot.

## If the tensioner itself needs calibration

If the module calibration is missing or invalid, the automatic routine stops. This is different from changing belt tension. [Switch back to Creality](08-switch-firmware.md) and follow the [K2 Plus Belt Auto Tension Module Calibration Process](https://wiki.creality.com/en/k2-flagship-series/k2-plus/belt-auto-tension-calibration), using the calibration firmware specified by Creality. After returning to K2 Unlocked, check the readings before rerunning belt tension.

*Screenshots are from the latest touchscreen develop simulator. The manual-adjustment values are an example, not measurements from a real printer.*
