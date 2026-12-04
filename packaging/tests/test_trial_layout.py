import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trial_layout import assembled_layout


class TrialLayout(unittest.TestCase):
    def test_touchscreen_owns_its_cache_and_thumbnails(self):
        users = {"root": 0, "klipper": 410, "moonraker": 411, "touchscreen": 412,
                 "camera": 413, "nginx": 414}
        groups = {**users, "k2-config": 420, "touchscreen": 422}
        layout = assembled_layout('{"directories":[]}', users, groups)
        entries = {entry["path"]: entry for entry in layout["directories"]}

        self.assertEqual(entries[".k2-unlocked/cache"],
                         {"path": ".k2-unlocked/cache", "mode": "0755", "uid": 0, "gid": 0})
        for path in (".k2-unlocked/cache/touchscreen",
                     ".k2-unlocked/cache/touchscreen/thumbnails"):
            with self.subTest(path=path):
                self.assertEqual(entries[path],
                                 {"path": path, "mode": "0750", "uid": 412, "gid": 422})
