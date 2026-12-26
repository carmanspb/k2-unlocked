"""Direct CFS application and independent simulated toolhead observations."""
import struct
import time
from pathlib import Path

from profiles import CFS


def connect(stack, start, key, command):
    name = CFS[key][0]
    Path('unit').write_text(f"""unit 43465341000000000000000a {name[:-4]}
selfstart 5
serial NOCRYVMCFS000000001
slot A spool AB1240276A21010010FFFFFF0330000001000000 100
slot B spool AB1240276A210100101E88E50330000005000000 100
slot C none
slot D none
path 1600
""")
    Path('cfs').write_text('tube 1600\n')
    machine = ('creality-unit,board=cfs,index=1,box=0,desc=unit,'
               'loader=fork/firmware/unit-boot/cfs.bin,flash=flash,'
               f'program=firmware/{name},link=world.cfs,store=store')
    proc = start(stack, 'box', ['./qemu', '-nodefaults', '-display', 'none', '-icount',
                                'shift=3,sleep=on,align=on', '-M', machine,
                                '-serial', 'unix:box1,server=on,wait=off',
                                '-serial', 'file:boxconsole'])
    for _ in range(200):
        if Path('box1').is_socket():
            command[2] += ',rs485-unit=box1,cfs-link=world.cfs,cfs=cfs'
            command.extend(['-chardev', 'socket,id=box1,path=box1'])
            return proc
        if proc.poll() is not None:
            break
        time.sleep(.05)
    raise RuntimeError('Direct CFS serial socket unavailable')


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
    console = Path('boxconsole')
    timeouts = console.read_bytes().count(b'feed extruder timeout') if console.exists() else None
    return dict(slots=slots, strokes=cuts, feed_timeouts=timeouts)
