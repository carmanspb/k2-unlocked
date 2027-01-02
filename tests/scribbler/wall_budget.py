"""Bounded host wall budget, independent of guest firmware or test timing."""
import os


# Explicit local override only. Hosted workflows retain the existing 63-minute
# exercise step and 75-minute job budgets until measured qualification warrants
# a separate CI decision. The caller must allow preparation/cleanup separately.
GENUINE_WALL_ENV = 'SCRIBBLER_GENUINE_WALL_SECONDS'
MAX_GENUINE_SECONDS = 4 * 60 * 60


def seconds(row, override=None):
    case = row['case']
    default = 900 if case in ('small', 'zero') else (
        3600 if case == 'cfs' or row.get('lifecycle') else 2400)
    override = os.environ.get(GENUINE_WALL_ENV) if override is None else override
    if override is None:
        return default
    if not row.get('genuine') or row['engine'] != 'guest':
        raise ValueError('Wall budget override requires a genuine ARM guest')
    if (not isinstance(override, str) or not override.isascii()
            or not override.isdecimal()):
        raise ValueError('Genuine wall budget must be integer seconds')
    if len(override) > len(str(MAX_GENUINE_SECONDS)):
        raise ValueError('Genuine wall budget outside allowed range')
    value = int(override)
    if not default <= value <= MAX_GENUINE_SECONDS:
        raise ValueError(f'Genuine wall budget must be {default}–{MAX_GENUINE_SECONDS} seconds')
    return value
