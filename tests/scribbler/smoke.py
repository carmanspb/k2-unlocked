"""Synthetic saved calibration and short virtual-SD prints for release guests."""


def points():
    # A shallow, non-flat slope with zero at the homing point. Comparing all
    # 121 readings distinguishes profile reuse from a new simulated probe run.
    return [[round((x - y) * 0.003, 3) for x in range(11)] for y in range(11)]


def profile(model):
    limit = {'K2Plus': 345, 'K2Pro': 295}[model]
    rows = '\n'.join('  ' + ', '.join(map(str, row)) for row in points())
    return f"""
[bed_mesh default]
version: 1
min_x: 5
min_y: 5
max_x: {limit}
max_y: {limit}
x_count: 11
y_count: 11
mesh_x_pps: 2
mesh_y_pps: 2
algo: bicubic
tension: 0.2
points:
{rows}
"""


def print_file(cfs, adaptive=False):
    """Three layers on the common bed area, with real tool selections."""
    lines = [
        '; Synthetic Scribbler release print',
        '; filament_type = PLA;PLA' if cfs else '; filament_type = PLA',
        '; filament_colour = #FFFFFF;#1E88E5' if cfs else '; filament_colour = #FFFFFF',
        '; filament used [mm] = 3.6,3.6' if cfs else '; filament used [mm] = 5.4',
        '; nozzle_temperature = 220,220' if cfs else '; nozzle_temperature = 220',
        '; nozzle_temperature_initial_layer = 220,220' if cfs else '; nozzle_temperature_initial_layer = 220',
        '; enable_prime_tower = 0',
    ]
    if cfs:
        lines.extend(['; single_extruder_multi_material = 1',
                      '; flush_volumes_matrix = 0,116,200,0'])
    start = 'START_PRINT EXTRUDER_TEMP=220 BED_TEMP=50'
    if adaptive:
        # The actual maximum extrusion coordinates of the squares below.
        start += f' PRINT_MIN=140,140 PRINT_MAX={172 if cfs else 152},152'
    lines.extend(['SET_PRINT_STATS_INFO TOTAL_LAYER=3',
                  start, 'T0', 'G90', 'G21', 'M83'])
    # Two squares on the first CFS layer, then one per layer. Keep the
    # T0 -> T1 -> T0 -> T1 transition sequence checked by the bus.
    tools = ((0, 1), (0,), (1,)) if cfs else ((0,), (0,), (0,))
    for layer, (height, selections) in enumerate(zip(('0.25', '0.45', '0.65'), tools), 1):
        lines.append(f'SET_PRINT_STATS_INFO CURRENT_LAYER={layer}')
        for tool in selections:
            x = 140 + 20 * tool
            if cfs and (layer > 1 or tool == 1):
                lines.append(f'T{tool}')
            lines.extend(['G1 Z1 F1200', f'G1 X{x} Y140 F6000', f'G1 Z{height} F1200',
                          f'G1 X{x + 12} E0.45 F1200', 'G1 Y152 E0.45',
                          f'G1 X{x} E0.45', 'G1 Y140 E0.45', 'M400'])
    lines.extend(['G1 E-0.5 F1800', 'G1 E0.5 F1800', 'END_PRINT'])
    return '\n'.join(lines) + '\n'
