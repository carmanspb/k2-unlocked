"""Gate genuine-controller qualification on direct, correlated wire evidence."""
import json
from pathlib import Path

import bus_faults
import profiles


RECEIPT = 'stock-controllers.json'


def expected_endpoints(row):
    inputs = profiles.controller_inputs(row)
    count = 4 if row['model'] == 'K2Plus' else 2
    endpoints = {('main', 'MOTOR', address): profiles.CONTROLLERS[inputs['MOTOR']][1]
                 for address in range(0x81, 0x81 + count)}
    endpoints['nozzle', 'EXTRUDER', 0x81] = profiles.CONTROLLERS[inputs['MOTOR']][1]
    endpoints['main', 'RFID', 0x11] = profiles.CONTROLLERS[inputs['RFID']][1]
    if 'BELT' in inputs:
        endpoints.update({('main', 'BELT', address): profiles.CONTROLLERS[inputs['BELT']][1]
                          for address in (0x21, 0x22)})
    return endpoints


def transaction_verified(record):
    try:
        request, response = (bytes.fromhex(record[key]) for key in ('request', 'response'))
        address = record['address']
        return (bus_faults.valid(request) and bus_faults.valid(response)
                and request[1] == response[1] == address
                and request[3:5] == response[3:5]
                and record['response_time'] >= record['request_time']
                and (record['role'] not in ('MOTOR', 'EXTRUDER')
                     or (bus_faults.motor_request(request, address)
                         and bus_faults.healthy_motor_reply(response, address))))
    except (ValueError, TypeError, KeyError, IndexError):
        return False


def verified(row, receipt):
    if not row.get('genuine'):
        return True
    try:
        endpoints = receipt['endpoints']
        expected = expected_endpoints(row)
        actual = {(entry['bus'], entry['role'], entry['address']): entry['sha256']
                  for entry in endpoints}
        return (receipt['modeled_responders'] == [] and len(actual) == len(endpoints)
                and actual == expected and all(transaction_verified(entry) for entry in endpoints))
    except (ValueError, TypeError, KeyError):
        return False


def read(row):
    if not row.get('genuine'):
        return {}
    try:
        receipt = json.loads(Path(RECEIPT).read_text())
        if Path('boards').read_text().strip():
            return {}
        printer = json.loads(Path('printer.json').read_text())
        if any(chip.get('behind') for chip in printer['mcus']):
            return {}
        return receipt if verified(row, receipt) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}
