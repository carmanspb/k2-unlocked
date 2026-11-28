import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("prepare_ota", Path(__file__).parents[1] / "prepare_ota.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.inputs = self.root / "artifacts"
        self.inputs.mkdir()
        self.workspace = self.root / "workspace"
        self.manifest = self.root / "manifest.json"
        self.data = {
            "schema_version": 1, "version": "0.1.0",
            "target": {"model": "F008", "board": "EXAMPLE", "structure_revision": "0"},
            "artifacts": [],
        }
        kernel = self.inputs / "kernel"
        kernel.write_bytes(b"synthetic kernel input; not bootable")
        self.add_item("platform", "kernel", kernel)
        self.add_tree("platform", "usr/lib/platform/example", b"platform fixture")

    def add_item(self, component, kind, path):
        self.data["artifacts"].append({
            "component": component, "repository": f"example/k2-unlocked-{component}",
            "version": "0.1.0", "kind": kind, "filename": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })

    def add_tree(self, component, name, content=b"fixture", member_type=None):
        path = self.inputs / f"{component}.tar"
        with tarfile.open(path, "w", format=tarfile.USTAR_FORMAT) as archive:
            entry = tarfile.TarInfo(name)
            entry.mode = 0o644
            if member_type:
                entry.type = member_type
                entry.linkname = "/mnt/UDISK"
                archive.addfile(entry)
            else:
                entry.size = len(content)
                archive.addfile(entry, io.BytesIO(content))
        self.add_item(component, "rootfs-tree", path)

    def run_prepare(self):
        self.manifest.write_text(json.dumps(self.data))
        MODULE.prepare(self.manifest, self.inputs, self.workspace)

    def test_valid_input_stages_without_unpacking(self):
        self.run_prepare()
        self.assertTrue((self.workspace / "inputs/platform/platform.tar").is_file())
        self.assertEqual(list((self.workspace / "rootfs").iterdir()), [])
        report = json.loads((self.workspace / "preparation.json").read_text())
        self.assertFalse(report["ota_image_created"])
        self.assertNotIn(str(self.root), (self.workspace / "manifest.json").read_text())

    def test_corruption_leaves_no_workspace(self):
        (self.inputs / "platform.tar").write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
            self.run_prepare()
        self.assertFalse(self.workspace.exists())

    def test_protected_paths_and_traversal(self):
        for name in ["mnt/UDISK/new-account.json", "overlay/upper/usr/bin/new",
                     "dev/mmcblk0", "boot/identity", "etc/dropbear/new-key",
                     "etc/config/new-file", "usr/share/cert/new.pem",
                     "usr/share/app/.ssh/authorized_keys", "usr/share/app/wifi_mac",
                     "usr/lib/app/session.key", "etc/shadow.bak", "etc/config.old/settings",
                     "usr/share/app/user_info.json.backup", "usr/lib/app/session.key.old", "/usr/bin/app", "usr/../mnt/UDISK/x"]:
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    MODULE.archive_path(name)

    def test_protected_file_rejects_whole_preparation(self):
        self.add_tree("touchscreen", "mnt/UDISK/new-settings.json")
        with self.assertRaisesRegex(ValueError, "Forbidden root"):
            self.run_prepare()
        self.assertFalse(self.workspace.exists())

    def test_symlink_and_hardlink_rejected(self):
        for kind in [tarfile.SYMTYPE, tarfile.LNKTYPE]:
            with self.subTest(kind=kind):
                self.data["artifacts"] = self.data["artifacts"][:2]
                self.add_tree("touchscreen", "usr/share/screen", member_type=kind)
                with self.assertRaisesRegex(ValueError, "Links and special"):
                    self.run_prepare()
                self.assertFalse(self.workspace.exists())

    def test_components_cannot_overwrite_files(self):
        self.add_tree("touchscreen", "usr/lib/platform/example")
        with self.assertRaisesRegex(ValueError, "Path collision"):
            self.run_prepare()
        self.assertFalse(self.workspace.exists())

    def test_file_cannot_replace_parent_directory(self):
        self.add_tree("touchscreen", "usr/lib/platform")
        with self.assertRaisesRegex(ValueError, "Path collision"):
            self.run_prepare()

    def test_private_key_and_saved_calibration_content_rejected(self):
        for name, content in [
            ("usr/share/app/template.txt", b"-----BEGIN OPENSSH PRIVATE KEY-----"),
            ("usr/share/app/printer.cfg", b"#*# SAVE_CONFIG section"),
        ]:
            with self.subTest(name=name):
                self.data["artifacts"] = self.data["artifacts"][:2]
                self.add_tree("config", name, content)
                with self.assertRaises(ValueError):
                    self.run_prepare()
                self.assertFalse(self.workspace.exists())

    def test_existing_workspace_is_preserved(self):
        self.workspace.mkdir()
        sentinel = self.workspace / "keep"
        sentinel.write_text("existing work")
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.run_prepare()
        self.assertEqual(sentinel.read_text(), "existing work")

    def test_manifest_requires_own_platform(self):
        self.data["artifacts"] = self.data["artifacts"][1:]
        with self.assertRaisesRegex(ValueError, "Own platform"):
            self.run_prepare()

    def test_artifact_filename_cannot_be_reused(self):
        self.data["artifacts"][1]["filename"] = "kernel"
        with self.assertRaisesRegex(ValueError, "Duplicate staged artifact"):
            self.run_prepare()

    def test_moving_ref_is_rejected(self):
        self.data["artifacts"][0]["version"] = "main"
        with self.assertRaisesRegex(ValueError, "pinned"):
            self.run_prepare()


if __name__ == "__main__":
    unittest.main()
