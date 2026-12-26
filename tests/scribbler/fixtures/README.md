# Neutral production print fixtures

These files are unedited G-code exports from OrcaSlicer 2.5.4, using its
official K2 Plus and K2 Pro 0.4 mm machine, 0.20 mm Standard process, and
CR-PLA filament profiles. The AppImage used was
`OrcaSlicer_Linux_AppImage_Ubuntu2404_V2.5.4.AppImage` (SHA-256
`aea86c5739040cec064a9e39b60ed3ac2eaa9e8955d2f5a72a2dc021cb91f594`).

Each geometry consists of a neutral 20 × 20 × 0.65 mm rectangular solid.
The external-spool fixture uses one solid. The CFS fixture uses two identical
solids assigned two different filament presets (white and blue), arranged
on the plate by OrcaSlicer. All have three layers, including the real slicer
header, extrusion moves, tool changes, and configuration footer.

Overrides to the normal profile:

- Machine start: `SET_PRINT_STATS_INFO TOTAL_LAYER=[total_layer_count]`,
  `START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single]`,
  `T[initial_tool]`.
- Machine end: `END_PRINT`.
- Layer change: `SET_PRINT_STATS_INFO CURRENT_LAYER={layer_num + 1}`.
- Clear before-layer-change, filament-change, and timelapse custom G-code.
- Relative extrusion, Klipper G-code, single-extruder multi-material mode;
  no manual filament-change mode.
- 0.20 mm layers, 0.25 mm initial layer; no supports or prime tower,
  15% sparse infill, by-layer printing. First layer and its infill 20 mm/s;
  outer and inner walls, top, internal solid and sparse infill 30 mm/s.

The flattened profiles and STL inputs were supplied to OrcaSlicer's CLI
using `--load-settings`, `--load-filaments`, `--load-filament-ids 1[,2]`,
`--arrange 1 --slice 0 --outputdir`. Each file's CONFIG_BLOCK records the
actual effective slicer settings. Do not run these fixtures on a physical
printer as part of the integration tests.
