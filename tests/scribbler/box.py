"""Direct CFS application and independent simulated toolhead observations."""
import struct
import time
from pathlib import Path

from profiles import CFS


def unit_description(index, name):
    from topology import unit_uid
    return f"""unit {unit_uid(index)} {name[:-4]}
selfstart 5
serial NOCRYVMCFS00000000{index + 1}
slot A spool AB1240276A21010010FFFFFF0330000001000000 100
slot B spool AB1240276A210100101E88E50330000005000000 100
slot C none
slot D none
path 1600
"""


def verify_refill_endpoint(proc, qmp):
    from controls import qmp_status
    from refill_case import require_plant_status
    for _ in range(200):
        if Path(qmp).is_socket():
            require_plant_status(qmp_status(qmp))
            return
        if proc.poll() is not None:
            break
        time.sleep(.05)
    raise RuntimeError('Genuine source-refill QMP capability unavailable')


def connect(stack, start, key, command, count=1, fault_control=False, refill=False):
    if refill and (key != 'G32-153' or count != 1 or not fault_control):
        raise ValueError('Source-refill requires the exact one-unit genuine CFS board')
    name = CFS[key][0]
    procs = {}
    sockets = []
    Path('cfs').write_text('tube 1600\n')
    for index in range(count):
        suffix = str(index + 1)
        desc, flash, store = 'unit' + suffix, 'flash' + suffix, 'store' + suffix
        sock, console = 'box' + suffix, 'boxconsole' + suffix + '.log'
        Path(desc).write_text(unit_description(index, name)
                              + ('refill-segments\n' if refill else ''))
        machine = (f'creality-unit,board=cfs,index={index + 1},box={index},desc={desc},'
                   f'loader=fork/firmware/unit-boot/cfs.bin,flash={flash},'
                   f'program=firmware/{name},link=world.cfs,store={store}')
        unit_command = ['./qemu', '-nodefaults', '-display', 'none', '-icount',
                        'shift=3,sleep=on,align=on', '-M', machine,
                        '-serial', f'unix:{sock},server=on,wait=off',
                        '-serial', f'file:{console}']
        if fault_control:
            unit_command += ['-qmp', f'unix:box-qmp{suffix},server=on,wait=off']
        if refill:
            with Path('commands.log').open('a') as stream:
                print(*unit_command, file=stream)
        proc = start(stack, sock, unit_command)
        procs[sock] = proc
        for _ in range(200):
            if Path(sock).is_socket():
                sockets.append(sock)
                break
            if proc.poll() is not None:
                raise RuntimeError(f'{sock} exited before opening serial port')
            time.sleep(.05)
        else:
            raise RuntimeError(f'{sock} direct serial socket unavailable')
        if refill:
            verify_refill_endpoint(proc, f'box-qmp{suffix}')
    if ',rs485-unit=' in command[2]:
        # Genuine stock controllers already own this bus; preserve their links.
        machine, units = command[2].split(',rs485-unit=', 1)
        ids, separator, rest = units.partition(',')
        command[2] = (machine + ',rs485-unit=' + ids + ':' + ':'.join(sockets)
                      + ',cfs-link=world.cfs,cfs=cfs' + separator + rest)
    else:
        command[2] += ',rs485-unit=' + ':'.join(sockets) + ',cfs-link=world.cfs,cfs=cfs'
    for sock in sockets:
        command.extend(['-chardev', f'socket,id={sock},path={sock}'])
    return procs


def observe(previous):
    try:
        with open('world.cfs', 'rb') as stream:
            data = stream.read(32)
    except FileNotFoundError:
        return previous
    if len(data) < 32:
        return previous
    active, slot, machine, cuts, _, _, position = struct.unpack('<6Id', data)
    if previous != (slot, cuts):
        with open('toolhead.tsv', 'a') as stream:
            print(active, slot, machine, cuts, position, sep='\t', file=stream)
    return slot, cuts


def evidence():
    slots = []
    cuts = 0
    if Path('toolhead.tsv').is_file():
        for line in Path('toolhead.tsv').read_text().splitlines():
            active, slot, machine, strokes, _ = line.split()
            if int(slot) and not (int(active) and int(machine)):
                raise ValueError('Missing toolhead coupling')
            if not slots or slots[-1] != int(slot):
                slots.append(int(slot))
            cuts = max(cuts, int(strokes))
    consoles = list(Path('.').glob('boxconsole*'))
    timeouts = sum(c.read_bytes().count(b'feed extruder timeout') for c in consoles) if consoles else None
    return dict(slots=slots, strokes=cuts, feed_timeouts=timeouts)
