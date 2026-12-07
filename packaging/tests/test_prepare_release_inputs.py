"""Check immutable release selection for the APK assembly workflow."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare_release_inputs as inputs


class ReleaseInputs(unittest.TestCase):
    def test_fetches_only_approved_feed_and_matching_platform_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifacts = root / "artifacts"
            manifest = root / "inputs.json"
            platform_revision = "a" * 40
            feed_revision = "b" * 40
            import hashlib
            def sha(data):
                return hashlib.sha256(data).hexdigest()

            files = {name: name.encode() for name in inputs.PLATFORM_ASSETS.values()}
            files["distribution-assets.json"] = json.dumps({
                "schema": 1, "platform_version": "1.2.3-alpha.1", "source_revision": platform_revision,
                "files": {name: sha(data) for name, data in files.items()},
            }).encode()
            files["apk-feed.tar.gz"] = b"approved signed feed"
            registry = {"channels": {"1": {
                "release_tag": "platform-1.2.3-alpha.1-feed-7", "sha256": sha(files["apk-feed.tar.gz"]),
            }}}
            def fetch(repo, tag, record, name, directory, checksum=None):
                data = files[name]
                (directory / name).write_bytes(data)
                if checksum is not None:
                    self.assertEqual(sha(data), checksum)
                return sha(data)

            with (patch.object(inputs, "load_registry", return_value=registry),
                  patch.object(inputs, "release", side_effect=[({}, platform_revision), ({}, feed_revision)]) as call,
                  patch.object(inputs, "fetch_asset", side_effect=fetch)):
                inputs.prepare("1.2.3-alpha.1", artifacts, manifest)
            result = json.loads(manifest.read_text())
            self.assertEqual(result["schema"], 2)
            self.assertEqual(set(result["artifacts"]), {"platform", "kernel", "platform-tools", "apk-feed"})
            self.assertEqual(result["artifacts"]["apk-feed"]["sha256"], registry["channels"]["1"]["sha256"])
            self.assertEqual(call.call_args_list[0].args, (inputs.PLATFORM, "v1.2.3-alpha.1"))
            self.assertTrue(call.call_args_list[0].kwargs["allow_prerelease"])
            self.assertEqual(call.call_args_list[1].args, (inputs.FEED_REPOSITORY, "platform-1.2.3-alpha.1-feed-7"))

    def test_requires_approved_major(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(inputs, "load_registry", return_value={"channels": {}}):
                with self.assertRaisesRegex(ValueError, "No approved feed"):
                    inputs.prepare("2.0.0", root / "artifacts", root / "manifest.json")
