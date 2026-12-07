#!/usr/bin/env python3
"""Validate the staged assembled-trial tree before invoking the slot packer."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tarfile
import tempfile

from prepare_ota import check_payload_content, check_protected_path, require
from stage_trial_rootfs import APP_SERVICES, DEFAULTS, STARTUP
from trial_tree import names, read_member
from verify_trial_inputs import ASSEMBLY_INPUTS_DIGEST, open_artifact


def audit_credentials(archive, members):
    for path, entry in members.items():
        if path == "etc/dropbear":
            require(entry.isdir(), "Expected the empty Dropbear state directory")
        elif path == "etc/hostname":
            require(read_member(archive, members, path, 32) == b"k2-unlocked\n",
                    "Expected the generic Platform hostname")
        elif path == "etc/hosts":
            hosts = read_member(archive, members, path, 256).split()
            require(hosts == [b"127.0.0.1", b"localhost", b"localhost.localdomain",
                              b"::1", b"localhost", b"localhost.localdomain"],
                    "Expected only the generic Platform loopback host records")
        elif path == "etc/shadow":
            rows = read_member(archive, members, path, 65536).splitlines()
            require(rows and all(len(fields := row.split(b":")) == 9
                                 and fields[1] in {b"!", b"!!", b"*"} for row in rows),
                    "Expected only locked accounts in the Platform shadow file")
        else:
            check_protected_path(path)
        if entry.isfile():
            with archive.extractfile(entry) as stream:
                check_payload_content(stream, path, allow_reference_text=True)


def validate_services(archive, members):
    services = (*STARTUP, *APP_SERVICES, "k2-bootsplash", "k2-trial-storage", "dropbear", "nginx")
    ssh_prepare = members.get("etc/init.d/k2-ssh-prepare")
    require(ssh_prepare and ssh_prepare.isfile() and ssh_prepare.mode & 0o111,
            "Missing executable SSH preparation service")
    dropbear = read_member(archive, members, "etc/conf.d/dropbear")
    require(b"rc_need=k2-ssh-prepare" in dropbear.splitlines(),
            "Dropbear must require SSH preparation")
    networking = read_member(archive, members, "etc/conf.d/k2-network")
    require(b"ssh_enabled=true" not in networking.splitlines(), "Network startup must not require SSH setup")
    report_paths = ("etc/init.d/k2-trial-report", "usr/libexec/k2-unlocked/trial-report",
                    "etc/runlevels/boot/k2-trial-report")
    if any(path in members for path in report_paths):
        require(all(path in members for path in report_paths), "Incomplete optional startup report service")
        reporter = members[report_paths[1]]
        require(reporter.isfile() and reporter.mode & 0o111, "Startup reporter must be executable")
        services += ("k2-trial-report",)
    for name in services:
        target = f"etc/init.d/{name}"
        require(target in members and members[target].isfile() and members[target].mode & 0o111,
                f"Missing executable OpenRC member: {name}")
        for level in ("boot", "default"):
            link = members.get(f"etc/runlevels/{level}/{name}")
            if link and link.issym() and link.linkname == "/" + target:
                break
        else:
            raise ValueError(f"Service is not enabled: {name}")
    for name in APP_SERVICES:
        script = read_member(archive, members, f"etc/init.d/{name}")
        require(not re.search(rb"\bk2-(?:storage|provision|startup-checker)\b", script),
                f"Legacy OpenRC dependency: {name}")
    require(not any(path in members for path in (
        "etc/init.d/k2-storage", "etc/init.d/k2-startup-checker",
        "etc/init.d/k2-ssh", "etc/init.d/k2-creality-bridge",
    )), "The trial contains excluded startup services")


def validate_payloads(archive, members):
    for path in ("usr/sbin/k2-bootsplash", "usr/sbin/k2-application-settings",
                 "usr/lib/k2-unlocked/klipper/klippy/chelper/c_helper.so",
                 "usr/lib/k2-unlocked/camera/k2-camera",
                 "usr/lib/k2-unlocked/touchscreen/k2-unlocked-screen"):
        entry = members.get(path)
        require(entry is not None and entry.isfile(), f"Missing ARMv7 executable or library: {path}")
        with archive.extractfile(entry) as stream:
            header = stream.read(20)
        require(header.startswith(b"\x7fELF\x01\x01") and header[18:20] == b"\x28\x00",
                f"Expected ARM ELF32: {path}")
    for web in ("mainsail", "fluidd"):
        require(f"var/www/{web}/index.html" in members and f"var/www/{web}/config.json" in members,
                f"Incomplete web client: {web}")
    require(any(PurePosixPath(path).suffix == ".ko" for path in members if path.startswith("lib/modules/")),
            "No kernel modules in staged tree")


def validate_settings(archive, members):
    layout = json.loads(read_member(archive, members, "etc/k2-unlocked/data-layout.json"))
    directories = {entry["path"]: entry for entry in layout["directories"]}
    settings = json.loads(read_member(archive, members, DEFAULTS + "settings.json"))
    require(settings and len({row["target"] for row in settings}) == len(settings),
            "Missing or duplicate application settings mappings")
    for row in settings:
        target = PurePosixPath(row["target"])
        require(not target.is_absolute() and ".." not in target.parts, "Unsafe settings target")
        parent = ".k2-unlocked/printer_data/config/printer/" + target.parent.as_posix()
        require(parent in directories and directories[parent]["mode"] == "2770",
                f"Settings parent is absent or has wrong permissions: {parent}")
        for model in ("K2Plus", "K2Pro"):
            source = DEFAULTS + row["source"].replace("{model}", model)
            require(source in members and members[source].isfile(), f"Missing bundled default: {source}")
    for name, mode in (
        (".k2-unlocked/system/platform/private", "0700"),
        (".k2-unlocked/printer_data/database", "0700"),
        (".k2-unlocked/scratch/nginx", "0700"),
    ):
        require(directories.get(name, {}).get("mode") == mode, f"Wrong storage mode: {name}")


def artifact_identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def validate(rootfs_tar):
    with open_artifact(rootfs_tar) as stream:
        original = artifact_identity(os.fstat(stream.fileno()))
        with tarfile.open(fileobj=stream) as archive:
            members = names(archive)
            audit_credentials(archive, members)
            digest = read_member(archive, members, ASSEMBLY_INPUTS_DIGEST, 65)
            require(re.fullmatch(rb"[0-9a-f]{64}\n", digest), "Invalid assembly inputs digest")
            validate_services(archive, members)
            validate_payloads(archive, members)
            validate_settings(archive, members)
        # Hash the descriptor we inspected and reject writes or replacement during validation.
        stream.seek(0)
        rootfs_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
        require(original == artifact_identity(os.fstat(stream.fileno())) ==
                artifact_identity(rootfs_tar.stat(follow_symlinks=False)),
                "Root filesystem changed during validation")
    return {"schema": 1, "inputs_sha256": digest.decode().strip(), "rootfs_sha256": rootfs_sha256}


def publish_receipt(receipt, output):
    with tempfile.TemporaryDirectory(prefix=".k2-receipt-", dir=output.parent) as directory:
        pending = Path(directory) / "receipt.json"
        with pending.open("x") as stream:
            json.dump(receipt, stream, indent=2, sort_keys=True)
            stream.write("\n")
        output.hardlink_to(pending)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rootfs-tar", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="Validation receipt for the slot packer")
    args = parser.parse_args()
    try:
        publish_receipt(validate(args.rootfs_tar), args.output)
    except (OSError, ValueError, tarfile.TarError, KeyError) as error:
        parser.exit(1, f"Staged tree failed validation: {error}\n")


if __name__ == "__main__":
    main()
