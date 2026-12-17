import hashlib
import io
import shutil
import subprocess
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slot_layers import split_rootfs
from pack_trial_slot import verify_models


class LayerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.root = self.work / "root.tar"
        self.files = {
            "etc/k2-unlocked/apk-feed.json": json.dumps({"packages": {"app": "1"}}),
            "lib/apk/db/installed": "P:app\nF:bin\nR:app\n\nP:alpine\nF:bin\nR:base\n",
            "lib/apk/db/triggers": "triggers",
            "etc/apk/world": "app",
            "bin/app": "executable",
            "bin/base": "alpine",
            "etc/fstab": "tmpfs /var/log tmpfs rw,size=8m 0 0",
        }
        for service in ("klipper", "moonraker"):
            self.files["etc/init.d/k2-" + service] = (
                f"mountpoint -q /mnt/UDISK\n{service}_data:=/mnt/UDISK/.k2-unlocked/printer_data\n"
                f"{service}_logs:=${service}_data/logs/{service}\n-l ${service}_logs/current.log")

    def split(self):
        with tarfile.open(self.root, "w") as archive:
            for name in ("etc", "etc/apk", "lib", "lib/apk", "lib/apk/db", "bin"):
                entry = tarfile.TarInfo(name)
                entry.type, entry.mode = tarfile.DIRTYPE, 0o755
                archive.addfile(entry)
            for name, text in self.files.items():
                entry = tarfile.TarInfo(name)
                entry.size, entry.mode = len(text.encode()), 0o755
                archive.addfile(entry, io.BytesIO(text.encode()))
        return split_rootfs(self.root, self.work)

    def test_installed_tree_has_one_copy_of_each_file(self):
        lower, upper = self.split()
        with tarfile.open(lower) as base, tarfile.open(upper) as layer:
            self.assertEqual(layer.getmember("work").mode, 0o700)
            self.assertEqual(layer.getmember("upper/bin/app").mode, 0o755)
            for path, data in self.files.items():
                writable = path in ("bin/app", "etc/apk/world") or path.startswith("lib/apk/db/")
                self.assertEqual(path in base.getnames(), not writable)
                self.assertEqual("upper/" + path in layer.getnames(), writable)
                stream = layer.extractfile("upper/" + path) if writable else base.extractfile(path)
                self.assertEqual(stream.read(), data.encode())

    def test_reject_missing_payload(self):
        del self.files["bin/app"]
        with self.assertRaisesRegex(ValueError, "absent"):
            self.split()

    def test_reject_rootfs_logs(self):
        for path in ("etc/fstab", "etc/init.d/k2-klipper", "etc/init.d/k2-moonraker"):
            saved = self.files[path]
            self.files[path] = ""
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "RAM-backed|UDISK"):
                self.split()
            self.files[path] = saved

    @unittest.skipUnless(shutil.which("debugfs") and shutil.which("mke2fs"), "ext4 tools")
    def test_model_readback_uses_inner_image_and_checks_digest(self):
        _, upper = self.split()
        # Older mke2fs releases accept only directories for -d.
        tree = self.work / "overlay"
        with tarfile.open(upper) as archive:
            archive.extractall(tree, filter="data")
        folder = self.work / "slot"
        folder.mkdir()
        slot = self.work / "rootfs.ext4"
        for image, source in ((folder / "writable.ext4", tree), (slot, folder)):
            subprocess.run(["mke2fs", "-q", "-t", "ext4", "-F", "-d", source, image, "24M"],
                           capture_output=True, check=True)
        digest = hashlib.sha256(b"executable").hexdigest()
        verify_models(slot, self.work, {"bin/app": digest}, True)
        with self.assertRaisesRegex(ValueError, "model differs"):
            verify_models(slot, self.work, {"bin/app": "0" * 64}, True)
