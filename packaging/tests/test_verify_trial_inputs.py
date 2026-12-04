import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_trial_inputs import REPOSITORIES, verify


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
