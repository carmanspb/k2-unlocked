"""Bounded host wall budget, independent of guest firmware or test timing."""
import os


# Explicit genuine-only override for measured slow firmware emulation.
# Regular release retains the original budgets. Hosted genuine steps reserve
# preparation/cleanup margin within the six-hour runner limit.
GENUINE_WALL_ENV = 'SCRIBBLER_GENUINE_WALL_SECONDS'
MAX_GENUINE_SECONDS = 19800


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
