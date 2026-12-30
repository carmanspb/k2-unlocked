# Set up OrcaSlicer or Creality Print

> [!IMPORTANT]
> **Set up your slicer before your first print.** Connecting to the printer leaves your slicer settings unchanged. A stock Creality Print profile can upload a file that K2 Unlocked rejects because it contains Creality’s `M8200` filament changes.
>
> Save a copy of your stock profile if you plan to switch back. Create a separate K2 Unlocked profile, complete steps 1 and 2, then **reslice your model**. Changing the profile won’t update existing G-code files.

## Step 1. Configure your slicer (required) {#step-1-basic-slicer-settings}

- **OrcaSlicer** → **Printer settings → Machine G-code**. Use the fields below for both one-filament and multicolor CFS jobs.
- **Creality Print** → **Printer settings → Basic information → Advanced**. For Creality Print 7.3.x, set **Calculation of flush amount slice** to **On**, then open **Machine gcode**. Use the same field values as in OrcaSlicer.

### Printer and process settings

| Where | Field | Value |
| --- | --- | --- |
| Printer → Basic information → Advanced | G-code flavor | Klipper |
| Printer → Basic information → Advanced | Use relative E distances | On |
| Creality Print → Printer → Basic information → Advanced | **Calculation of flush amount slice** | **On** (7.3.x) |
| Printer → Multimaterial | **Single Extruder Multi Material** | **On** for all jobs |
| Printer → Multimaterial | **Manual Filament Change** | **Off** for CFS and the external spool |
| Process → Multimaterial → Prime tower | **Prime tower** | **On** to use a tower |
| Printer → Multimaterial → Wipe tower | **Purge in prime tower** | **On** for tower purge, **Off** for chute purge |
| OrcaSlicer → Printer → Multimaterial → Wipe tower | **Wipe tower type** | **Type 2** |
| Process | Print sequence | By layer |

### Flush calculation in Creality Print

In Creality Print 7.3.x, turn on **Calculation of flush amount slice** under **Printer settings → Basic information → Advanced**, just above **Cooling Fan**. Keep the [Machine start G-code](#machine-start-g-code) and [empty Change filament G-code](#fields-to-leave-empty) settings below.

This selects the newer filament change and flush planning, avoiding additional stock filament-start movements. It can also affect prime tower structure and towerless planning. The slicer's material and time estimates may decrease because it no longer includes the printer-side purge in those estimates; the printer still purges filament when needed.

Tested in Creality Print 7.3.4.6465 with a prime tower and tower purge, a prime tower with chute purge, and no prime tower. Older Creality Print versions may use different stock filament scripts.


## Step 2. Set up Machine G-code (required) {#step-2-passing-proper-values-to-print-routines}


In **Printer settings → Basic information → Accessory**, keep **Support controlling chamber temperature** (OrcaSlicer) or **Support control chamber temperature** (Creality Print) enabled.

For each filament preset you use, open **Filament settings → Filament → Print chamber temperature**:

- Set **Target** (OrcaSlicer) or **Chamber temperature** (Creality Print) to the desired temperature. Set it to **0** if you don't want chamber heating.
- Turn off **Activate temperature control**.

This lets K2 Unlocked handle chamber heating together with bed heating during print preparation. Otherwise, OrcaSlicer may insert a blocking `M191` command before the machine start G-code and wait for the chamber before heating the bed.

### Machine start G-code

After updating K2 Unlocked, replace the old machine start G-code in your OrcaSlicer or Creality Print profile with the example below, then reslice your model. Older files without valid print boundaries still print, but selecting **Calibrate before printing** will measure the full bed.

```gcode
SET_PRINT_STATS_INFO TOTAL_LAYER=[total_layer_count]
START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single] CHAMBER_TEMP=[overall_chamber_temperature] PRINT_MIN={first_layer_print_min[0]},{first_layer_print_min[1]} PRINT_MAX={first_layer_print_max[0]},{first_layer_print_max[1]}
T[initial_tool]
```
> [!TIP]
> `CHAMBER_TEMP` passes the highest chamber temperature of the filaments used in the print. Turning off **Activate temperature control** does not clear your saved chamber temperature. Use a chamber temperature of **0** for every filament if your printer has no chamber heater.

> [!NOTE]
> ### Adaptive bed mesh
>
> `PRINT_MIN` and `PRINT_MAX` pass the first-layer XY boundaries from either slicer. These parameters are optional for ordinary printing.
>
> Select **Calibrate before printing** to measure just the print area plus a small margin when you already have a saved `default` mesh that covers the full bed. The temporary mesh is used for this print and does not replace the saved mesh. If the full mesh or valid print boundaries are missing, the printer probes the full bed instead.
>
> Custom on-bed extrusion outside the slicer-defined area isn’t covered. Omit both parameters and select **Calibrate before printing** to measure the full bed.
>
> [How calibration works](../features/05-klipper/06-klipper-calibrate-before-printing.md)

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

On v5.6.0, a custom or older Creality Print filament preset can contain `SET_TEMPERATURE_FAN_TARGET TEMPERATURE_FAN=chamber_fan TARGET=30` in its filament end G-code. Remove that line from your K2 Unlocked preset if you are using v5.6.0, which does not define that fan name. The chamber fan name is restored in releases after v5.6.0.

### Z offset in OrcaSlicer

Open **Printer settings → Basic information → Printable space**, enable **Advanced**, and check **Z offset**. Leave it at 0 unless you intentionally want a slicer-specific offset. A positive value increases the nozzle-to-bed distance and a negative value reduces it by changing Z coordinates in the generated G-code. Save the profile and reslice after changing it.

See [First-layer issues](../faq/11-first-layer-issues.md) for live Z offset, printer-specific correction and thermal compensation. Don’t compensate for the same error in both the printer and slicer.


## Step 3. Connect your slicer for live CFS data (optional) {#step-3-optional-connect-slicer-to-get-live-cfs-data}

### Enable Creality Print in K2 Unlocked.

Under **Settings → Features → Creality Bridge**, turn on **Creality Bridge** and **Creality Print** to enable the local connection for either slicer.

### Connect OrcaSlicer {#orcaslicer}

> [!NOTE]
> **First time here?**
> [Set up the printer profile](#step-1-basic-slicer-settings) and [Machine G-code](#step-2-passing-proper-values-to-print-routines) before sending a print.
> **Adaptive bed mesh:**
> In OrcaSlicer, open **Printer settings → Machine G-code** and replace your machine start G-code with the [updated example](#machine-start-g-code), which passes `PRINT_MIN` and `PRINT_MAX` to `START_PRINT`. Existing users should update their profile and reslice. See [Adaptive bed mesh](#adaptive-bed-mesh) for when the printer uses these boundaries.


1. In **Prepare**, select the preset for your K2 model and nozzle, then click **Connection**, the signal icon beside **Printer**.
2. Set **Host Type** to **CrealityPrint**. Click **Browse** to find the printer, or enter its IP address without a port in **Hostname, IP or URL**. Click **Test**, then **OK** to save.
3. To sync your CFS spools, set **Printer Agent** to **CrealityPrint** under **Printer settings → Basic information → Advanced**.
4. If you use Creality filament, open a filament preset drop-down in **Prepare → Filament** and choose **Add/Remove filament**. In **System Filaments**, select **Creality** under **Vendor**, check the presets for the spools you use (such as **Hyper PLA** or **ENDER FAST PLA**), and click **Confirm**.
5. In **Prepare → Filament**, click **Synchronize filament list from AMS**.

If **Calibrate before printing** is missing in the send window, check that **Host Type** is **CrealityPrint** and use the printer’s IP address alone. Remove any port suffix (for example, `:4409`).

If **Connection** is hidden, turn off **Use printer agents instead of print hosts** under **Preferences → Developer → Experimental Features** while setting the address.

### Connect Creality Print {#creality-print}
> > [!NOTE]
> **First time here?**
>  [Set up the printer profile](#step-1-basic-slicer-settings) and [Machine G-code](#step-2-passing-proper-values-to-print-routines) before sending a print.
>
> **Adaptive bed mesh:**
>  In Creality Print, open **Printer settings → Machine G-code** and replace your machine start G-code with the [updated example](#machine-start-g-code), which passes `PRINT_MIN` and `PRINT_MAX` to `START_PRINT`. Existing users should update their profile and reslice. See [Adaptive bed mesh](#adaptive-bed-mesh) for when the printer uses these boundaries.
>

Open **Device → Add Printer**. Use **Scan to Add** to find the printer or **Manual Add** to enter its IP address. Follow the [Creality Print guide for finding a printer on your local network](https://wiki.creality.com/en/software/6-0/multi-color-printing).

## Start a print

Slice and send the file. When the printer asks for your filament assignments, [match each filament to a loaded spool](../features/04-multicolor/04-multicolor-print.md).

To swap colors by hand on the external spool holder, add both colors in the slicer and assign the second color where you want the change. Map both colors to **External**. When the **Change filament** dialog opens, replace the filament and select **Resume print**.

[Creality Print uploaded the file but won’t start the job (error 1000)?](../faq/10-creality-print-start-error.md)
