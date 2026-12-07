"""Geometry of the ext4 container used by Platform slots."""

import struct

SLOT_SIZE = 300 * 1024 * 1024


def ext4_geometry(image):
    image.seek(1024)
    superblock = image.read(1024)
    if len(superblock) != 1024 or superblock[56:58] != b'\x53\xef':
        raise ValueError('Expected an ext4 filesystem')
    blocks = struct.unpack_from('<I', superblock, 4)[0]
    shift = struct.unpack_from('<I', superblock, 24)[0]
    if shift > 2:
        raise ValueError('Unsupported slot block size')
    return blocks << (10 + shift)
