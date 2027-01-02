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


def packet_offsets(parser, data):
    offset = 0
    while offset + 5 <= len(data):
        # Use the packaged decoder's bounds, sequence and CRC checks.
        length = parser.check_packet(data[offset:offset + 64])
        if length > 0:
            if length > 5:  # acknowledgments carry no messages
                yield offset, data[offset:offset + length]
            offset += length
        else:
            offset += 1


def packets(parser, data):
    return (packet for _, packet in packet_offsets(parser, data))


def capture_offsets():
    return {str(index): {direction: Path(f'mcu{index}-{direction}.bin').stat().st_size
                         for direction in ('tx', 'rx')} for index in range(len(MCUS))}


def identify_packets(parser, responses):
    data = bytearray()
    complete = None
    for packet in packets(parser, responses):
        if packet[2] != 0:  # fixed identify_response message ID
            continue
        try:
            params = parser.parse(packet)
        except (parser.error, IndexError):
            continue
        if params.get('#name') != 'identify_response':
            continue
        offset, chunk = params['offset'], bytes(params['data'])
        if complete is not None:
            if offset == 0 and chunk:
                raise ValueError('Unexpected new MCU identify session after startup')
            continue
        if offset > len(data):
            raise ValueError('Noncontiguous MCU identify chunks')
        if offset < len(data):
            if data[offset:offset + len(chunk)] != chunk:
                raise ValueError('Conflicting duplicate MCU identify response')
            continue
        if not chunk:
            if not data:
                raise ValueError('Empty MCU identify')
            complete = bytes(data)
        else:
            data.extend(chunk)
    if complete is None:
        raise ValueError('Missing complete actual MCU identify response')
    return complete


def message_sequence(parser, data):
    for offset, packet in packet_offsets(parser, data):
        try:
            messages = parser.dump(packet)
        except (parser.error, IndexError):
            continue
        for message in messages[1:]:
            yield offset, message


def message_counts(parser, data, predicate):
    return sum(predicate(message) for _, message in message_sequence(parser, data))


def emergency_proof(index, parser_type, offsets=None):
    tx = Path(f'mcu{index}-tx.bin').read_bytes()
    rx = Path(f'mcu{index}-rx.bin').read_bytes()
    dictionary = identify_packets(parser_type(), rx)
    parser = parser_type()
    parser.process_identify(dictionary)
    tx_messages = list(message_sequence(parser, tx))
    emergencies = [offset for offset, message in tx_messages if message.split(' ', 1)[0] == 'emergency_stop']
    if not emergencies or not any(offset < emergencies[0] and message.split(' ', 1)[0] == 'queue_step'
                                  for offset, message in tx_messages):
        raise ValueError(f'{MCUS[index]} lacks emergency command after observed MCU motion commands')
    tx_min, rx_min = (offsets['tx'], offsets['rx']) if offsets is not None else (0, 0)
    commands = sum(offset >= tx_min for offset in emergencies)
    responses = sum(offset >= rx_min and message.split(' ', 1)[0] in ('shutdown', 'is_shutdown')
                    and 'Command request' in message for offset, message in message_sequence(parser, rx))
    if not commands or not responses:
        raise ValueError(f'{MCUS[index]} lacks actual emergency command/MCU shutdown response')
    return dict(mcu=MCUS[index], commands=commands, shutdown_responses=responses,
                dictionary_sha256=hashlib.sha256(dictionary).hexdigest(), single_identify=True,
                motion_before_emergency=True, scope='post_injection' if offsets is not None else 'whole_run')


def verify_emergencies(offsets=None):
    parser_type = load_parser()
    return [emergency_proof(index, parser_type, offsets[str(index)] if offsets else None)
            for index in range(len(MCUS))]
