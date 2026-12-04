#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Package the assembled slot and pinned Platform stager for one-time boot."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import zipfile

from pack_developer_boot import ext4_geometry
from pack_trial_slot import SLOT_SIZE
from prepare_ota import require
from trial_tree import names, read_member
from verify_trial_inputs import artifact_digest, manifest_digest, verify


STAGER = {
    "stage-once.py": "platform/slot-trial/stage-once.py",
    "support/stock_wifi.py": "platform/slot-trial/stock_wifi.py",
    "support/boot-selection": "platform/update/boot-selection",
    "support/stock-boot-template": "compatibility-check/runtime/stock-boot-template",
    **{f"support/{name}": f"shared/{name}" for name in
       ("baseline.py", "pair_storage.py", "pair_transaction.py", "stock_helpers.py")},
}


def bundle(manifest, artifact_dir, slot, receipt, output):
    paths = verify(manifest, artifact_dir)
    require(receipt.get("layout") == "squashfs-overlay"
            and receipt["rootfs_sha256"] == artifact_digest(slot), "Slot does not match its pack receipt")
    require(receipt.get("inputs_sha256") == manifest_digest(manifest),
            "Assembly inputs do not match the slot pack receipt")
    with slot.open("rb") as stream:
        require(slot.stat().st_size == SLOT_SIZE and ext4_geometry(stream) == SLOT_SIZE,
                "Invalid root filesystem slot geometry")
    output = output.absolute()
    require(not output.exists() and not output.is_symlink(), "Trial ZIP destination already exists")
    with (tarfile.open(paths["kernel"]) as kernel, tarfile.open(paths["platform-tools"]) as tools,
          tempfile.TemporaryDirectory(prefix=".k2-bundle-", dir=output.parent) as scratch):
        kernel_files, tool_files = names(kernel), names(tools)
        kernel_record = json.loads(read_member(kernel, kernel_files, "manifest.json"))
        require(kernel_record.get("model") == "shared", "Expected a shared Platform kernel")
        boot_name = kernel_record["boot_image"]
        boot = read_member(kernel, kernel_files, boot_name, 16 * 1024 * 1024)
        require(len(boot) == 16 * 1024 * 1024 and boot.startswith(b"ANDROID!"),
                "Boot image does not fit the boot slot")
        boot_digest = hashlib.sha256(boot).hexdigest()
        require(boot_digest == kernel_record["files"][boot_name], "Boot image digest differs")
        data = json.dumps({
            "schema": 1,
            "profile": "minimal-linux",
            "kernel_release": kernel_record["module_release"],
            "layout": "squashfs-overlay",
            "files": {"boot.img": boot_digest, "rootfs.ext4": receipt["rootfs_sha256"]},
        }, indent=2, sort_keys=True).encode() + b"\n"

        release = Path(scratch) / "trial.zip"
        with zipfile.ZipFile(release, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for destination, source in STAGER.items():
                archive.writestr(destination, read_member(tools, tool_files, source))
            archive.writestr("boot.img", boot)
            archive.writestr("minimal-image.json", data)
            archive.writestr("assembly-inputs.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
            with slot.open("rb") as stream, archive.open("rootfs.ext4", "w") as target:
                shutil.copyfileobj(stream, target)
        require(artifact_digest(slot) == receipt["rootfs_sha256"], "Slot changed during bundle creation")
        release.chmod(0o600)
        output.hardlink_to(release)
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("manifest", "artifacts", "slot", "receipt", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    args = parser.parse_args()
    try:
        digest = bundle(json.loads(args.manifest.read_text()), args.artifacts, args.slot,
                        json.loads(args.receipt.read_text()), args.output)
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        parser.exit(1, f"Assembled trial bundle failed: {error}\n")
    print(f"Manifest SHA-256: {digest}")


if __name__ == "__main__":
    main()
