import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('sync_inventory', ROOT / 'packaging/sync_inventory.py')
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class SyncInventory(unittest.TestCase):
    def test_refresh_only_generated_region_and_pin(self):
        source = (ROOT / 'installer/setup.py').read_text()
        upstream = source.replace('class Stock:', 'class Stock:\n    # new').replace('def main(', 'def unrelated(')
        result = sync.sync(source, upstream, '1' * 40)
        self.assertEqual(sync.pinned(result), '1' * 40)
        self.assertEqual(sync.block(result), sync.block(upstream))
        self.assertNotIn('def unrelated(', result)
        self.assertEqual(sync.sync(result, upstream, '2' * 40), result)
        for malformed in (source + sync.END, source + sync.START, 'empty'):
            with self.assertRaises(ValueError):
                sync.sync(source, malformed, '2' * 40)
