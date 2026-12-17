#!/usr/bin/env python3
"""Pack a validated assembled trial tree into the Platform SquashFS slot format."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from prepare_ota import require
from slot_layers import split_rootfs
from slot_image import SLOT_SIZE, ext4_geometry
from trial_tree import names
from verify_trial_inputs import artifact_digest, manifest_digest, verify


PACKER = "platform/build/build-slot-rootfs.py"


def extract_packer(archive, directory):
    members = names(archive)
    require(PACKER in members and members[PACKER].isfile(), "Platform slot packer is missing")
    for path, item in members.items():
        if path != PACKER and not path.startswith("platform/build/support/"):
            continue
        if item.isdir():
            continue
        require(item.isfile(), f"Unsafe Platform packer member: {path}")
        destination = directory / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        with archive.extractfile(item) as source, destination.open("xb") as target:
            shutil.copyfileobj(source, target)
    return directory / PACKER


def verify_models(slot, work, model_digests, split):
    if not model_digests:
        return
    image = "writable.ext4" if split else "base.squashfs"
    subprocess.run(["debugfs", "-R", f"dump /{image} {image}", str(slot)],
                   cwd=work, check=True, capture_output=True)
    for path, checksum in model_digests.items():
        command = (["debugfs", "-R", f"cat /upper/{path}", image] if split else
                   ["unsquashfs", "-cat", image, path])
        data = subprocess.check_output(command, cwd=work, stderr=subprocess.PIPE)
        require(hashlib.sha256(data).hexdigest() == checksum,
                f"Packed Print Watch model differs from validated inputs: {path}")


def pack(manifest, artifacts, rootfs, receipt, compiler, output):
    paths = verify(manifest, artifacts)
    inputs_sha256 = manifest_digest(manifest)
    require(receipt.get("inputs_sha256") == inputs_sha256,
            "Assembly inputs do not match the root filesystem validation receipt")
    expected = receipt["rootfs_sha256"]
    require(receipt.get("schema") == 1 and artifact_digest(rootfs) == expected,
            "Root filesystem digest differs from the validation receipt")
    output = output.absolute()
    require(not output.exists() and not output.is_symlink(), "Slot image destination already exists")
    with tempfile.TemporaryDirectory(prefix=".k2-pack-", dir=output.parent) as scratch:
        work = Path(scratch)
        with tarfile.open(paths["platform-tools"]) as archive:
            packer = extract_packer(archive, work)
        slot = work / "rootfs.ext4"
        split = manifest["schema"] == 2
        lower, upper = split_rootfs(rootfs, work) if split else (rootfs, None)
        result = subprocess.run(
            ["python3", str(packer), "--rootfs-tar", str(lower.absolute()),
             "--output", str(slot), "--cc", str(compiler.absolute()),
             *(["--upper-tar", str(upper)] if split else [])],
            check=True, capture_output=True, text=True,
        )
        require(artifact_digest(rootfs) == expected, "Root filesystem changed while packing")
        layout = json.loads(result.stdout)
        require(layout.get("layout") == "squashfs-overlay", "Platform packer did not return a SquashFS slot")
        with slot.open("rb") as stream:
            require(slot.stat().st_size == SLOT_SIZE and ext4_geometry(stream) == SLOT_SIZE,
                    "Slot image does not match the 300 MiB partition")
        if split:
            require(layout.get("writable_preallocated") is True, "Platform did not preallocate the APK overlay")
        verify_models(slot, work, receipt.get("model_sha256"), split)
        output.hardlink_to(slot)
    return {**layout, "inputs_sha256": inputs_sha256, "assembled_rootfs_sha256": expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("manifest", "artifacts", "rootfs-tar", "receipt", "cc", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    args = parser.parse_args()
    try:
        result = pack(json.loads(args.manifest.read_text()), args.artifacts, args.rootfs_tar,
                      json.loads(args.receipt.read_text()), args.cc, args.output)
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"Slot packer failed: {error.stderr or error}\n")
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        parser.exit(1, f"Trial slot packing failed: {error}\n")
    print(json.dumps({**result, "rootfs_sha256": artifact_digest(args.output)}, sort_keys=True))


if __name__ == "__main__":
    main()
