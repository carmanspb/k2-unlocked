#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Validate the staged assembled-trial tree before invoking the slot packer."""

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

from prepare_ota import check_payload_content, check_protected_path, require
from stage_trial_rootfs import APP_SERVICES, DEFAULTS, STARTUP
from trial_tree import names, read_member
from verify_trial_inputs import ASSEMBLY_INPUTS_DIGEST, artifact_digest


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


def validate(rootfs_tar):
    with tarfile.open(rootfs_tar) as archive:
        members = names(archive)
        audit_credentials(archive, members)
        digest = read_member(archive, members, ASSEMBLY_INPUTS_DIGEST, 65)
        require(re.fullmatch(rb"[0-9a-f]{64}\n", digest), "Invalid assembly inputs digest")
        inputs_sha256 = digest.decode().strip()
        for name in (*STARTUP, *APP_SERVICES, "k2-bootsplash", "k2-trial-storage", "k2-trial-report", "dropbear", "nginx"):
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
        require(any(PurePosixPath(path).suffix == ".ko" for path in members if path.startswith("lib/modules/")),
                "No kernel modules in staged tree")
    return {"schema": 1, "inputs_sha256": inputs_sha256, "rootfs_sha256": artifact_digest(rootfs_tar)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rootfs-tar", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="Validation receipt for the slot packer")
    args = parser.parse_args()
    try:
        receipt = validate(args.rootfs_tar)
        with args.output.open("x") as stream:
            json.dump(receipt, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except (OSError, ValueError, tarfile.TarError, KeyError) as error:
        parser.exit(1, f"Staged tree failed validation: {error}\n")


if __name__ == "__main__":
    main()
