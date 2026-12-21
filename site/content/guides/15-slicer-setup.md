# Set up OrcaSlicer or Creality Print

- **OrcaSlicer** → **Printer settings → Machine G-code**. Use the fields below for both one-filament and multicolor CFS jobs.
- **Creality Print** → **Printer settings → Basic information → Advanced**. Set **multicolor method** to **Off**, then open **Machine gcode**. Use the same field values as in OrcaSlicer.

Use one printer preset for one-filament and multicolor jobs, whether you use CFS slots or the external spool. **Single Extruder Multi Material** tells the slicer that several filaments can share the same nozzle. A job that uses one filament selects its spool at the start and has no mid-print color changes. When a job switches filaments, K2 Unlocked changes between assigned CFS slots automatically or prompts you when you need to swap an external spool.

## Printer and process settings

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

## Paste the full G-code into each field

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

Keep **Filament start G-code** and **Filament end G-code** from your filament preset.

## Start a print

Slice and send the file. When the printer asks for your filament assignments, [match each filament to a loaded spool](04-multicolor.md#match-each-job-filament-to-a-loaded-spool).

To swap colors by hand on the external spool holder, add both colors in the slicer and assign the second color where you want the change. Map both colors to **External**. When the **Change filament** dialog opens, replace the filament and select **Resume print**.
