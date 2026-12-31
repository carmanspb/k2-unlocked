import gzip
import tempfile
import unittest
from pathlib import Path

from ramroot import MAX_RAM_WORKSPACE, compress_initramfs


class RamRoot(unittest.TestCase):
    def test_compression_is_lossless_and_reduces_reserved_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'init.cpio'
            packed = root / 'init.cpio.gz'
            contents = b'070701' + bytes(range(256)) * 4096
            source.write_bytes(contents)
            compress_initramfs(source, packed)
            self.assertEqual(gzip.decompress(packed.read_bytes()), contents)
            self.assertLess(packed.stat().st_size, source.stat().st_size)

    def test_uncompressed_workspace_limit_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'init.cpio'
            with source.open('wb') as stream:
                stream.truncate(MAX_RAM_WORKSPACE)
            packed = root / 'init.cpio.gz'
            with self.assertRaisesRegex(ValueError, 'RAM workspace too large'):
                compress_initramfs(source, packed)
            self.assertFalse(packed.exists())
