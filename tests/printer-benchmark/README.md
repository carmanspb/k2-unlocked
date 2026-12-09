# K2 Unlocked printer benchmarks

These model-specific G-code files help firmware developers compare stock Creality and K2 Unlocked during a simulated print without filament. They target approximately 15 minutes of active motion, excluding homing, initial heating, and cooldown.

## Files

Creality stock firmware:

- [K2 Plus benchmark](k2-unlocked-k2-plus-benchmark-15min.gcode)
- [K2 Pro benchmark](k2-unlocked-k2-pro-benchmark-15min.gcode)

K2 Unlocked firmware:

- [K2 Plus benchmark](k2-unlocked/k2-unlocked-k2-plus-benchmark-15min.gcode)
- [K2 Pro benchmark](k2-unlocked/k2-unlocked-k2-pro-benchmark-15min.gcode)

For each printer, the Creality and K2 Unlocked versions contain identical motion and temperature commands. Only the external-spool selection command and its comment differ. Both models use the same motion pattern sequence, with repetitions adjusted to the model's working area and motion limits.

## External-spool selection

The Creality stock files start with `BOX_ENABLE_CFS_PRINT ENABLE=0`. This selects non-CFS printing; the command appears in the stock Klipper box wrapper and the stock master-server binary in the extracted V1.1.4.11 firmware. The K2 Unlocked files use `CFS_READ_PRINT_SETTINGS SOURCE=EXTERNAL`, which maps logical tools to the external holder for the loaded virtual SD file without performing a filament load. Do not substitute a numeric tool selection.

These commands select the source for the print, not a filament-free mode. Confirm the exact installed firmware supports the command and supports a filament-free job with its normal protections before running either file. The command behavior on a physical printer has not been validated.

## Workload

| Phase | Nominal duration | XY speeds (mm/s) | Acceleration (% of rated max) | Bed target (°C) | Nozzle target (°C) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal | 2 min | 60–200 | 20–40 | 40 | 180 |
| Fast | 3 min | 100–300 | 40–60 | 50 | 190 |
| High-speed | 3 min | 150–450 | 60–80 | 60 | 200 |
| Complex | 3 min | 100–500 | 50–90 | 70 | 185 |
| Rated maximum | 2 min | 160–600 | 75–100 | 70 | 195 |
| Variable | 2 min | 60–450 | 20–80 | 70 | 175 |

Each simulated layer includes full-area infill and diagonal moves, small segmented irregular perimeters, short zigzags, travel between four islands, 0.6 mm retractions and Z-hops, and 0.12 mm Z progression. Simulated extrusion uses a 0.45 mm line width and 1.75 mm filament diameter. The fan target changes by phase. Layer comments and M73 progress updates provide print metadata without artificial console flooding.

| Bound | K2 Plus | K2 Pro |
| --- | ---: | ---: |
| X and Y coordinates | 10–340 mm | 10–290 mm |
| Rated acceleration | 30,000 mm/s² | 20,000 mm/s² |
| Maximum requested XY speed | 600 mm/s | 600 mm/s |
| Z speed requested | 8 mm/s | 8 mm/s |
| Benchmark starting Z | 35 mm | 35 mm |

## Before you run

Verify that the exact printer and firmware support each command, that homing completes normally, the bed and toolhead are unobstructed, and the machine supports filament-free operation with its normal safeguards.
Do not use the files if the firmware refuses a filament-free job or invokes automatic loading.

The files use normal homing, then command Z35 before heating and starting active motion. Subsequent Z commands are at or above Z35. Homing itself is an exception to the clearance requirement. Initial bed and nozzle temperatures are reached before motion; later targets change without waiting. No extrusion occurs before the nozzle's initial heating wait. The files do not call start-print, purge, load-filament, or CFS macros and do not disable runout or thermal protection. A firmware-specific automatic action can still occur; check this before running. Supervise the test and stop it if a fault, unexpected motion, or filament-loading action occurs.

## Compare results

Use the matching firmware-specific file for the same printer model. Keep camera, touchscreen, and Moonraker clients and subscribed objects consistent. Collect telemetry separately, including CPU, memory, host and MCU timing, communication errors, and subscription update rates.

The duration is a planning estimate based on independent trapezoidal or triangular moves. Actual durations depend on lookahead, configured limits, pressure advance, and firmware behavior. Measure the active duration on the printer before using the files for a formal performance comparison. A two-minute nominal maximum phase does not guarantee exactly two minutes of wall-clock time.

At completion, the files wait for queued motion, turn off the nozzle and bed heaters and part-cooling fan, and report 100% progress. They retain the lowered bed position.
