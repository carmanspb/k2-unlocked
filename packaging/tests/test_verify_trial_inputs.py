import hashlib
import io
import tarfile
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bundle_assembled_trial import bundle
from pack_trial_slot import pack
from stage_trial_rootfs import add_configuration, APP_SERVICES
from trial_tree import names, Overlay
from validate_trial_rootfs import audit_credentials
from verify_trial_inputs import REPOSITORIES, artifact_digest, manifest_digest, verify


class TrialInputs(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        artifacts = {}
        for role, repo in REPOSITORIES.items():
            filename = role + ".tar"
            payload = role.encode()
            (self.root / filename).write_bytes(payload)
            artifacts[role] = {
                "repository": "carmanspb/" + repo,
                "branch": "develop",
                "revision": "a" * 40,
                "filename": filename,
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        self.manifest = {"schema": 1, "artifacts": artifacts}

    def test_verifies_every_role(self):
        self.assertEqual(verify(self.manifest, self.root).keys(), REPOSITORIES.keys())

    def test_rejects_changed_artifact(self):
        (self.root / "camera.tar").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "digest differs: camera"):
            verify(self.manifest, self.root)

    def test_rejects_mismatched_platform_tooling(self):
        self.manifest["artifacts"]["platform-tools"]["revision"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "same revision"):
            verify(self.manifest, self.root)

    def test_refuses_symlink_artifact(self):
        link = self.root / "camera.tar"
        link.rename(self.root / "elsewhere.tar")
        link.symlink_to("elsewhere.tar")
        with self.assertRaises(OSError):
            verify(self.manifest, self.root)


    def test_receipts_reject_another_manifest_for_the_same_payload(self):
        payload = self.root / "rootfs"
        payload.write_bytes(b"packed filesystem")
        receipt = {
            "schema": 1,
            "layout": "squashfs-overlay",
            "inputs_sha256": manifest_digest(self.manifest),
            "rootfs_sha256": artifact_digest(payload),
        }
        self.manifest["artifacts"]["kernel"]["revision"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "inputs do not match.*validation receipt"):
            pack(self.manifest, self.root, payload, receipt, self.root / "cc", self.root / "slot")
        with self.assertRaisesRegex(ValueError, "inputs do not match.*pack receipt"):
            bundle(self.manifest, self.root, payload, receipt, self.root / "trial.zip")

    def test_model_defaults_reject_saved_calibration(self):
        tar = self.root / "config.tar"
        with tarfile.open(tar, "w") as archive:
            for path, payload in (
                *((f"services/init.d/{service}", b"#!/bin/sh\n") for service in APP_SERVICES),
                ("printer/klipper/models/k2-plus.cfg",
                 b"[printer]\n#*# <---------------------- SAVE_CONFIG ---------------------->\n"),
            ):
                entry = tarfile.TarInfo(path)
                entry.size = len(payload)
                archive.addfile(entry, io.BytesIO(payload))
        with tarfile.open(tar) as archive:
            with self.assertRaisesRegex(ValueError, "SAVE_CONFIG|calibration"):
                add_configuration(Overlay(), (archive, names(archive)))


    def test_nginx_snippets_reject_protected_filenames_and_private_keys(self):
        files = [
            *(f"services/init.d/{service}" for service in APP_SERVICES),
            "printer/klipper/models/k2-plus.cfg", "printer/klipper/models/k2-pro.cfg",
            "printer/moonraker/moonraker.conf", "printer/camera/camera.json",
            "printer/touchscreen/native-screen.cfg", "services/fluidd/config.json",
            "services/mainsail/config.json", "services/nginx/k2-unlocked.conf",
        ]
        for filename, error in (("server.key", "credential filename"), ("server.conf", "Private key content")):
            with self.subTest(filename=filename):
                tar = self.root / "config.tar"
                with tarfile.open(tar, "w") as archive:
                    fixtures = [(file, b"# fixture\n") for file in files]
                    fixtures.append(("services/nginx/snippets/" + filename,
                                     b"-----BEGIN PRIVATE KEY-----\n"))
                    for path, payload in fixtures:
                        entry = tarfile.TarInfo(path)
                        entry.size = len(payload)
                        archive.addfile(entry, io.BytesIO(payload))
                with tarfile.open(tar) as archive:
                    with self.assertRaisesRegex(ValueError, error):
                        add_configuration(Overlay(), (archive, names(archive)))


    def test_staged_tree_rejects_device_credentials(self):
        archive_path = self.root / "staged.tar"
        for path, data, error in (
            ("etc/dropbear/dropbear_ed25519_host_key", b"dummy private key", "Protected path"),
            ("etc/unrelated.conf", b"-----BEGIN PRIVATE KEY-----\n", "Private key content"),
            ("etc/shadow", b"root:dummy-hash:0:0:0:0:0:0:0\n", "Expected only locked accounts"),
        ):
            with self.subTest(path=path):
                with tarfile.open(archive_path, "w") as archive:
                    entry = tarfile.TarInfo(path)
                    entry.size = len(data)
                    archive.addfile(entry, io.BytesIO(data))
                with tarfile.open(archive_path) as staged:
                    with self.assertRaisesRegex(ValueError, error):
                        audit_credentials(staged, names(staged))
