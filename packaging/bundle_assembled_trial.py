#!/usr/bin/env python3
"""Package the assembled slot, standalone Platform installer and licenses."""

import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil
import runpy
import tarfile
import tempfile
import zipfile

from prepare_ota import require
from slot_image import SLOT_SIZE, ext4_geometry
from trial_tree import names, read_member
from verify_trial_inputs import artifact_digest, manifest_digest, verify


SWITCH_SOURCE = "platform/slot-trial/k2-switch.py"
INSTALLER_SOURCES = (
    "platform/slot-trial/k2-install.py", "platform/slot-trial/stock_wifi.py",
    "platform/slot-trial/k2-cleanup.py", "platform/slot-trial/installation_files.py",
    "platform/update/boot-selection", "compatibility-check/runtime/stock-boot-template",
    "platform/build/support/installer_bundle.py",
    *(f"shared/{name}" for name in ("baseline.py", "pair_storage.py", "pair_transaction.py", "stock_helpers.py")),
)


def prepare_installer(tools, tool_files, scratch, rootfs):
    source_root = scratch / "platform-source"
    optional = (SWITCH_SOURCE,) if SWITCH_SOURCE in tool_files else ()
    for path in (*INSTALLER_SOURCES, *optional):
        destination = source_root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(read_member(tools, tool_files, path))
    builder = runpy.run_path(str(source_root / "platform/build/support/installer_bundle.py"))
    installer = builder["installer_source"](source_root)
    licenses = scratch / "licenses"
    builder["export_licenses"](rootfs, licenses)
    switcher = builder["switch_source"](source_root) if "switch_source" in builder else None
    require(callable(builder.get("cleanup_source")), "Platform tools must provide the standalone installation cleanup builder")
    cleanup = builder["cleanup_source"](source_root)
    return installer, switcher, cleanup, licenses, builder["README_TEXT"]


def write_package(release, slot, boot, data, installer, switcher, cleanup, licenses, readme):
    with zipfile.ZipFile(release, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("k2-install.py", installer)
        if switcher is not None:
            archive.writestr("k2-switch.py", switcher)
        archive.writestr("k2-cleanup.py", cleanup)
        archive.writestr("README.md", readme)
        archive.writestr("boot.img", boot)
        archive.writestr("manifest.json", data)
        archive.writestr("licenses/", "")
        for path in sorted(licenses.rglob("*")):
            if path.is_file():
                archive.write(path, "licenses/" + path.relative_to(licenses).as_posix())
        with slot.open("rb") as stream, archive.open("rootfs.ext4", "w") as target:
            shutil.copyfileobj(stream, target)



def firmware_identity(rootfs):
    with tarfile.open(rootfs) as assembled:
        members = names(assembled)
        if "etc/k2-unlocked/firmware-version" not in members:
            return {}
        release = read_member(assembled, members, "usr/lib/os-release", 8192).decode()
        platform = re.findall(r'^K2_PLATFORM_VERSION="?([0-9a-z.-]+)"?$', release, re.M)
        require(len(platform) == 1, "Missing Platform version")
        alpine = read_member(assembled, members, "etc/alpine-release", 64).decode().strip()
        require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", alpine), "Invalid Alpine release")
        version = read_member(assembled, members, "etc/k2-unlocked/firmware-version", 128).decode().strip()
        return {"platform_version": platform[0], "alpine_version": alpine, "firmware_version": version}


def bundle(manifest, artifact_dir, slot, receipt, output, *, rootfs=None, updater_source_revision=None):
    paths = verify(manifest, artifact_dir)
    require(receipt.get("layout") == "squashfs-overlay"
            and receipt["rootfs_sha256"] == artifact_digest(slot), "Slot does not match its pack receipt")
    require(receipt.get("inputs_sha256") == manifest_digest(manifest),
            "Assembly inputs do not match the slot pack receipt")
    require(rootfs is not None and receipt.get("assembled_rootfs_sha256") == artifact_digest(rootfs),
            "Assembled root filesystem does not match the slot receipt")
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
        identity = firmware_identity(rootfs)
        if updater_source_revision is not None:
            require(manifest['schema'] == 2 and re.fullmatch(r'[0-9a-f]{40}', updater_source_revision),
                    'Expected exact updater source for assembled firmware')
            identity['updater_source_revision'] = updater_source_revision
        data = json.dumps({
            **identity,
            "schema": 1,
            "profile": "firmware" if manifest["schema"] == 2 else "minimal-linux",
            "models": ["k2-plus", "k2-pro"],
            "kernel_release": kernel_record["module_release"],
            "layout": "squashfs-overlay",
            "writable_image_bytes": receipt.get("writable_image_bytes"),
            "assembly_inputs_sha256": manifest_digest(manifest),
            "assembly_inputs": manifest,
            "files": {"boot.img": boot_digest, "rootfs.ext4": receipt["rootfs_sha256"]},
        }, indent=2, sort_keys=True).encode() + b"\n"

        release = Path(scratch) / "trial.zip"
        installer, switcher, cleanup, licenses, readme = prepare_installer(tools, tool_files, Path(scratch), rootfs)
        write_package(release, slot, boot, data, installer, switcher, cleanup, licenses, readme)
        require(artifact_digest(rootfs) == receipt["assembled_rootfs_sha256"], "Assembled root filesystem changed")
        require(artifact_digest(slot) == receipt["rootfs_sha256"], "Slot changed during bundle creation")
        release.chmod(0o600)
        output.hardlink_to(release)
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("manifest", "artifacts", "slot", "receipt", "rootfs-tar", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    parser.add_argument("--updater-source-revision")
    args = parser.parse_args()
    try:
        digest = bundle(json.loads(args.manifest.read_text()), args.artifacts, args.slot,
                        json.loads(args.receipt.read_text()), args.output, rootfs=args.rootfs_tar, updater_source_revision=args.updater_source_revision)
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        parser.exit(1, f"Assembled trial bundle failed: {error}\n")
    print(f"Manifest SHA-256: {digest}")


if __name__ == "__main__":
    main()
