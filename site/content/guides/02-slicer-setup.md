# Set up OrcaSlicer or Creality Print

>[!NOTE]
> I recommend these settings to get benefits of flush matrix, print routines integration, and live CFS data

## Step 1. Basic Slicer settings

- **OrcaSlicer** → **Printer settings → Machine G-code**. Use the fields below for both one-filament and multicolor CFS jobs.
- **Creality Print** → **Printer settings → Basic information → Advanced**. Set **multicolor method** to **Off**, then open **Machine gcode**. Use the same field values as in OrcaSlicer.


### Printer and process settings

| Where | Field | Value |
| --- | --- | --- |
| Printer → Basic information → Advanced | G-code flavor | Klipper |
| Printer → Basic information → Advanced | Use relative E distances | On |
| Printer → Multimaterial | **Single Extruder Multi Material** | **On** for all jobs |
| Printer → Multimaterial | **Manual Filament Change** | **Off** for CFS and the external spool |
| Process → Multimaterial → Prime tower | **Prime tower** | **On** to use a tower |
| Printer → Multimaterial → Wipe tower | **Purge in prime tower** | **On** for tower purge, **Off** for chute purge |
| OrcaSlicer → Printer → Multimaterial → Wipe tower | **Wipe tower type** | **Type 2** |
| Process | Print sequence | By layer |

Use **Flushing volumes** in the slicer to tune each color pair. K2 Unlocked reads the print file and sends the purge to the chute when the slicer hasn't scheduled it in the tower.

## Step 2. Passing proper  values to print routines

### Machine start G-code

```gcode
SET_PRINT_STATS_INFO TOTAL_LAYER=[total_layer_count]
START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single]
T[initial_tool]
```
### Layer change G-code

```gcode
SET_PRINT_STATS_INFO CURRENT_LAYER={layer_num + 1}
```
### Machine end G-code

```gcode
END_PRINT
```

### Fields to leave empty

| Field | Value |
| --- | --- |
| Before layer change G-code | Empty |
| Change filament G-code | Empty |
| Timelapse G-code / Time lapse G-code | Empty |
| Time flush G-code (Creality Print) | Empty |

## Step 3: Optional connect slicer to get live CFS data

### Enable Creality Print in K2 Unlocked.

Under **Settings → Features → Creality Bridge**, turn on **Creality Bridge** and **Creality Print** to enable the local connection for either slicer.

### OrcaSlicer

1. In **Prepare**, select the preset for your K2 model and nozzle, then click **Connection**, the signal icon beside **Printer**.
2. Set **Host Type** to **CrealityPrint**. Click **Browse** to find the printer, or enter its IP address in **Hostname, IP or URL**. Click **Test**, then **OK** to save.
3. To sync your CFS spools, set **Printer Agent** to **CrealityPrint** under **Printer settings → Basic information → Advanced**.
4. If you use Creality filament, open a filament preset drop-down in **Prepare → Filament** and choose **Add/Remove filament**. In **System Filaments**, select **Creality** under **Vendor**, check the presets for the spools you use (such as **Hyper PLA** or **ENDER FAST PLA**), and click **Confirm**.
5. In **Prepare → Filament**, click **Synchronize filament list from AMS**.

If **Connection** is hidden, turn off **Use printer agents instead of print hosts** under **Preferences → Developer → Experimental Features** while setting the address.

### Creality Print

Open **Device → Add Printer**. Use **Scan to Add** to find the printer or **Manual Add** to enter its IP address. Follow the [Creality Print guide for finding a printer on your local network](https://wiki.creality.com/en/software/6-0/multi-color-printing).

## Start a print

Slice and send the file. When the printer asks for your filament assignments, [match each filament to a loaded spool](../features/00-multicolor/02-multicolor-print.md).

To swap colors by hand on the external spool holder, add both colors in the slicer and assign the second color where you want the change. Map both colors to **External**. When the **Change filament** dialog opens, replace the filament and select **Resume print**.
