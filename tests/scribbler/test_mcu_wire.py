"""Check the test-only wire observer's capture and identity boundaries."""
import unittest
from unittest.mock import Mock, patch

import mcu_wire


class McuWire(unittest.TestCase):
    def test_capture_preserves_original_socket_and_endpoint(self):
        client = ['qemu', '-serial', 'unix:uart0']
        mcu_wire.capture_serial(client, 0, server=False)
        self.assertEqual(client, ['qemu', '-serial', 'chardev:k2-mcu-0', '-chardev',
                                  'socket,id=k2-mcu-0,path=uart0,logfile=mcu0-tx.bin,logappend=off'])
        server = ['qemu', '-serial', 'unix:uart1,server=on,wait=off']
        mcu_wire.capture_serial(server, 1, server=True)
        self.assertEqual(server, ['qemu', '-serial', 'chardev:k2-mcu-1', '-chardev',
                                  'socket,id=k2-mcu-1,path=uart1,server=on,wait=off,'
                                  'logfile=mcu1-rx.bin,logappend=off'])

    def test_identify_requires_contiguous_matching_chunks_and_terminal(self):
        parser = Mock()
        parser.error = ValueError
        first = {'#name': 'identify_response', 'offset': 0, 'data': b'abc'}
        duplicate = dict(first)
        terminal = dict(first, offset=3, data=b'')
        with patch.object(mcu_wire, 'packets', return_value=[b'xx\x00'] * 3):
            parser.parse.side_effect = [first, duplicate, terminal]
            self.assertEqual(mcu_wire.identify_packets(parser, b''), b'abc')
            parser.parse.side_effect = [first, dict(first, data=b'bad'), terminal]
            with self.assertRaisesRegex(ValueError, 'Conflicting duplicate'):
                mcu_wire.identify_packets(parser, b'')
        with patch.object(mcu_wire, 'packets', return_value=[b'xx\x00'] * 3):
            parser.parse.side_effect = [first, terminal, first]
            with self.assertRaisesRegex(ValueError, 'Unexpected new MCU identify'):
                mcu_wire.identify_packets(parser, b'')
        with patch.object(mcu_wire, 'packets', return_value=[b'xx\x00']):
            parser.parse.side_effect = [first]
            with self.assertRaisesRegex(ValueError, 'Missing complete'):
                mcu_wire.identify_packets(parser, b'')
