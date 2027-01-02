"""Host-only proof of emergency commands and genuine standard MCU responses.

QEMU chardev logging keeps the existing serial sockets and records bytes on
both endpoints. Decode with the exact packaged Klipper parser and the
firmware's observed identify response. Raw captures remain in the test
workspace; only the bounded proof is published in the actor receipt.
"""
import hashlib
import importlib.util
from pathlib import Path

PARSER = Path('root/usr/lib/k2-unlocked/klipper/klippy/msgproto.py')
MCUS = ('mcu', 'nozzle_mcu')


def capture_serial(command, index, server):
    name = f'k2-mcu-{index}'
    path = f'uart{index}'
    option = f'unix:{path},server=on,wait=off' if server else f'unix:{path}'
    endpoint = command.index(option)
    command[endpoint] = f'chardev:{name}'
    options = f'socket,id={name},path={path}'
    if server:
        options += ',server=on,wait=off'
    # Each chardev writes in one direction: MCU endpoint=response, host endpoint=command.
    direction = 'rx' if server else 'tx'
    command.extend(['-chardev', options + f',logfile=mcu{index}-{direction}.bin,logappend=off'])


def load_parser():
    spec = importlib.util.spec_from_file_location('scribbler_mcu_msgproto', PARSER)
    parser = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parser)
    return parser.MessageParser


def packets(parser, data):
    offset = 0
    while offset + 5 <= len(data):
        # Use the packaged decoder's bounds, sequence and CRC checks.
        length = parser.check_packet(data[offset:offset + 64])
        if length > 0:
            if length > 5:  # acknowledgments carry no messages
                yield data[offset:offset + length]
            offset += length
        else:
            offset += 1


def identify_packets(parser, responses):
    data = bytearray()
    for packet in packets(parser, responses):
        try:
            params = parser.parse(packet)
        except (parser.error, IndexError):
            continue
        if params.get('#name') != 'identify_response':
            continue
        offset, chunk = params['offset'], bytes(params['data'])
        if offset > len(data):
            raise ValueError('Noncontiguous MCU identify chunks')
        if offset < len(data):
            if data[offset:offset + len(chunk)] != chunk:
                raise ValueError('Conflicting duplicate MCU identify response')
            continue
        if not chunk:
            if not data:
                raise ValueError('Empty MCU identify')
            return bytes(data)
        data.extend(chunk)
    raise ValueError('Missing complete actual MCU identify response')


def message_counts(parser, data, predicate):
    count = 0
    for packet in packets(parser, data):
        try:
            messages = parser.dump(packet)
        except (parser.error, IndexError):
            continue
        count += sum(predicate(message) for message in messages[1:])
    return count


def emergency_proof(index, parser_type):
    tx = Path(f'mcu{index}-tx.bin').read_bytes()
    rx = Path(f'mcu{index}-rx.bin').read_bytes()
    dictionary = identify_packets(parser_type(), rx)
    parser = parser_type()
    parser.process_identify(dictionary)
    commands = message_counts(parser, tx, lambda m: m.split(' ', 1)[0] == 'emergency_stop')
    responses = message_counts(parser, rx, lambda m: m.split(' ', 1)[0] in ('shutdown', 'is_shutdown')
                               and 'Command request' in m)
    if not commands or not responses:
        raise ValueError(f'{MCUS[index]} lacks actual emergency command/MCU shutdown response')
    return dict(mcu=MCUS[index], commands=commands, shutdown_responses=responses,
                dictionary_sha256=hashlib.sha256(dictionary).hexdigest())


def verify_emergencies():
    parser_type = load_parser()
    return [emergency_proof(index, parser_type) for index in range(len(MCUS))]
