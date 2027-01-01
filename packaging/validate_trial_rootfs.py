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
from stage_trial_rootfs import APP_SERVICES, DEFAULTS, LOG_COLLECTOR_TARGET, PRINT_WATCH, STARTUP, recorder_services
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
    services = (*STARTUP, *APP_SERVICES, PRINT_WATCH, *recorder_services(members), "k2-bootsplash", "dropbear", "nginx")
    apk_managed = "etc/k2-unlocked/apk-feed.json" in members
    if apk_managed:
        services += ("k2-creality-bridge",)
    ssh_prepare = members.get("etc/init.d/k2-ssh-prepare")
    require(ssh_prepare and ssh_prepare.isfile() and ssh_prepare.mode & 0o111,
            "Missing executable SSH preparation service")
    dropbear = read_member(archive, members, "etc/conf.d/dropbear")
    require(b"rc_need=k2-ssh-prepare" in dropbear.splitlines(),
            "Dropbear must require SSH preparation")
    networking = read_member(archive, members, "etc/conf.d/k2-network")
    require(b"ssh_enabled=true" not in networking.splitlines(), "Network startup must not require SSH setup")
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
        "etc/init.d/k2-ssh", "etc/init.d/k2-dev-wifi",
        "etc/init.d/k2-trial-storage", "etc/init.d/k2-trial-report",
        "etc/init.d/k2-boot-confirm", "etc/init.d/k2-firmware-update",
    )), "The trial contains excluded startup services")
    if apk_managed:
        require("etc/runlevels/boot/k2-creality-bridge" not in members,
                "Bridge must start in the default runlevel")
    else:
        require("etc/init.d/k2-creality-bridge" not in members, "The legacy trial excludes Bridge")


def validate_hardware(archive, members):
    rules = read_member(archive, members, "etc/mdev.conf")
    for name, prefix in (("video-device", b"-video[0-9]+"), ("serial-device", b"-ttyACM[0-9]+")):
        path = "usr/libexec/k2-unlocked/" + name
        entry = members.get(path)
        require(entry and entry.isfile() and entry.size and entry.mode & 0o111,
                f"Missing executable hardware hook: {path}")
        require(any(line.endswith(b"*/" + path.encode()) and line.split()[:1] == [prefix]
                    for line in rules.splitlines()), f"Missing mdev rule for {name}")
    modules = [path for path in members if path.startswith("lib/modules/") and path.endswith(".ko")]
    releases = {path.split("/")[2] for path in modules}
    require(len(releases) == 1, "Expected modules for exactly one kernel release")
    release = releases.pop()
    root = f"lib/modules/{release}/"
    aliases = read_member(archive, members, root + "modules.alias")
    dependencies = read_member(archive, members, root + "modules.dep")
    expected = {"brcmfmac", "brcmutil", "cfg80211"}
    # Older Broadcom-only kernels remain installable. Reject partial AIC bundles.
    if b"aic8800" in aliases or any("/aic8800" in path for path in modules):
        expected.update(("aic8800_bsp", "aic8800_fdrv"))
    for name in sorted(expected):
        matches = [path for path in modules if path.endswith("/" + name + ".ko")]
        require(len(matches) == 1, f"Missing or duplicate Wi-Fi module: {name}")
        path = matches[0]
        data = read_member(archive, members, path, 32 * 1024 * 1024)
        require(data.startswith(b"\x7fELF\x01\x01") and data[18:20] == b"\x28\x00" and
                b"vermagic=" + release.encode() + b" " in data, f"Wrong kernel or architecture: {name}")
        require(any(line.startswith(path[len(root):].encode() + b":") for line in dependencies.splitlines()),
                f"Unindexed Wi-Fi module: {name}")


def validate_payloads(archive, members):
    collector = members.get(LOG_COLLECTOR_TARGET)
    require(collector is not None and collector.isfile() and collector.mode == 0o755,
            "Missing executable log collector: " + LOG_COLLECTOR_TARGET)
    recorder = tuple("usr/sbin/" + name for name in recorder_services(members))
    for path in (*recorder, "usr/sbin/k2-network", "usr/sbin/k2-bootsplash", "usr/sbin/k2-boot-cleanup", "usr/sbin/k2-application-settings",
                 "usr/lib/k2-unlocked/klipper/klippy/chelper/c_helper.so",
                 "usr/lib/k2-unlocked/camera/k2-camera",
                 "usr/lib/k2-unlocked/print-watch/runner",
                 "usr/lib/k2-unlocked/touchscreen/k2-unlocked-screen"):
        entry = members.get(path)
        require(entry is not None and entry.isfile(), f"Missing ARMv7 executable or library: {path}")
        if path == "usr/sbin/k2-network":
            require(entry.mode & 0o111, "Network service is not executable")
        with archive.extractfile(entry) as stream:
            header = stream.read(20)
        require(header.startswith(b"\x7fELF\x01\x01") and header[18:20] == b"\x28\x00",
                f"Expected ARM ELF32: {path}")
    for web in ("mainsail", "fluidd"):
        require(f"var/www/{web}/index.html" in members and f"var/www/{web}/config.json" in members,
                f"Incomplete web client: {web}")
    validate_hardware(archive, members)


def validate_settings(archive, members):
    layout_path = ("etc/k2-unlocked/data-layout-assembled.json"
                   if "etc/k2-unlocked/apk-feed.json" in members else "etc/k2-unlocked/data-layout.json")
    layout = json.loads(read_member(archive, members, layout_path))
    directories = {entry["path"]: entry for entry in layout["directories"]}
    settings = json.loads(read_member(archive, members, DEFAULTS + "settings.json"))
    require(settings and len({row["target"] for row in settings}) == len(settings),
            "Missing or duplicate application settings mappings")
    for row in settings:
        target = PurePosixPath(row["target"])
        require(not target.is_absolute() and ".." not in target.parts, "Unsafe settings target")
        parent = ".k2-unlocked/printer_data/config"
        if target.parent.as_posix() != ".":
            parent += "/" + target.parent.as_posix()
        require(parent in directories and directories[parent]["mode"] == "2770",
                f"Settings parent is absent or has wrong permissions: {parent}")
        for model in ("K2Plus", "K2Pro"):
            source = DEFAULTS + row["source"].replace("{model}", model)
            require(source in members and members[source].isfile(), f"Missing bundled default: {source}")
    backup_path = ".k2-unlocked/printer_data/config/backups"
    backup = directories.get(backup_path, {})
    require(backup.get("user") == "root" and backup.get("group") == "k2-config"
            and backup.get("mode") == "3770", f"Expected root:k2-config 3770 at {backup_path}")
    for name, mode in (
        (".k2-unlocked/printer_data/config", "2770"),
        (".k2-unlocked/printer_data/upload-tmp", "2770"),
        (".k2-unlocked/system/platform/private", "0700"),
        (".k2-unlocked/printer_data/database", "0700"),
        (".k2-unlocked/scratch/nginx", "0700"),
    ):
        require(directories.get(name, {}).get("mode") == mode, f"Wrong storage mode: {name}")


def validate_apk_ownership(records, packages, members):
    paths = set()
    for record in records:
        lines = record.splitlines()
        name = next((line[2:] for line in lines if line.startswith("P:")), None)
        if name not in packages:
            continue
        directory = ""
        for line in lines:
            if line.startswith("F:"):
                directory = line[2:]
            elif line.startswith(("M:", "a:")):
                require(line[2:].startswith("0:0:"), f"Non-root ownership in APK metadata: {name}")
            elif line.startswith("R:"):
                path = str(PurePosixPath(directory) / line[2:])
                paths.add(path)
                entry = members.get(path)
                require(entry is not None and entry.uid == 0 and entry.gid == 0,
                        f"APK-owned file is absent or not root-owned: {path}")
    return paths


def validate_print_watch_model(archive, members, stem, model_id):
    prefix = "usr/share/k2-unlocked/print-watch/"
    model = json.loads(read_member(archive, members, prefix + stem + "-manifest.json"))
    assets = model.get("assets", {})
    require(model.get("schema") == 1 and model.get("model_id") == model_id
            and set(assets) == {stem + ".param", stem + ".bin"},
            f"Invalid Print Watch model manifest: {stem}")
    if stem == "failed-print":
        require(model.get("runtime_io") == {"input_blob": "in0", "output_blob": "out0",
                                           "output_type": "failure_probability"},
                "Invalid failed-print inference contract")
        for notice in ("LICENSE.md", "THIRD_PARTY_NOTICES.md", "AGPL-3.0.txt", "APACHE-2.0.txt"):
            path = "usr/share/licenses/k2-print-watch-model-failed-print/" + notice
            require(path in members and members[path].isfile() and members[path].size > 0,
                    f"Missing failed-print notice: {notice}")
    digests = {}
    for name, expected in assets.items():
        entry = members.get(prefix + name)
        require(entry is not None and entry.isfile() and entry.size == expected["bytes"] > 0,
                f"Missing or incomplete Print Watch model asset: {name}")
        with archive.extractfile(entry) as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == expected["sha256"],
                    f"Print Watch model asset checksum mismatch: {name}")
        digests[prefix + name] = expected["sha256"]
    return digests


def validate_hardware_bus(archive, members, packages):
    from apk_feed import HARDWARE_BUS_PACKAGES

    pair = set(packages) & HARDWARE_BUS_PACKAGES
    if not pair:
        return  # Historical signed feeds did not contain the native bus.
    require(pair == HARDWARE_BUS_PACKAGES, "Incomplete Hardware Bus package pair")
    main = "usr/sbin/k2-hardware-bus"
    files = {
        main: 0o755,
        "etc/init.d/k2-hardware-bus": 0o755,
        "etc/k2-unlocked/hardware-bus/recovery-v1.conf": 0o644,
        "etc/k2-unlocked/hardware-bus/readiness-v1.conf": 0o644,
        "usr/share/licenses/k2-unlocked-hardware-bus/LICENSE": 0o644,
    }
    for name in ("k2_hardware_bus_client.py", "k2_hardware_bus_cfs.py",
                 "k2_hardware_bus_codec.py", "k2_hardware_bus_context.py"):
        files["usr/lib/k2-unlocked/klipper/klippy/extras/" + name] = 0o644
    for path, mode in files.items():
        entry = members.get(path)
        require(entry is not None and entry.isfile() and entry.size > 0
                and entry.mode == mode and entry.uid == 0 and entry.gid == 0,
                f"Missing or invalid Hardware Bus package file: {path}")
    with archive.extractfile(members[main]) as stream:
        header = stream.read(20)
    require(header.startswith(b"\x7fELF\x01\x01") and header[18:20] == b"\x28\x00",
            "Expected ARM ELF32 for Hardware Bus")
    script = read_member(archive, members, "etc/init.d/k2-klipper")
    require(any(b"k2-hardware-bus" in line.split()[1:]
                for line in script.splitlines() if line.lstrip().startswith(b"need ")),
            "Klipper must require the Hardware Bus service")
    layout_path = "etc/k2-unlocked/data-layout-assembled.json"
    layout = json.loads(read_member(archive, members, layout_path))
    log_path = ".k2-unlocked/printer_data/logs/hardware-bus"
    directories = {entry["path"]: entry for entry in layout["directories"]}
    entry = directories.get(log_path, {})
    require(entry.get("user") == "klipper" and entry.get("group") == "klipper"
            and entry.get("mode") == "0750", "Invalid Hardware Bus log directory ownership")


def validate_apk_state(archive, members):
    if "etc/k2-unlocked/apk-feed.json" not in members:
        return
    from apk_feed import BED_DEBRIS_MODEL, FAILED_PRINT_MODEL, PUBLIC_KEY, repository_url, parse_tag

    feed = json.loads(read_member(archive, members, "etc/k2-unlocked/apk-feed.json"))
    require(feed.get("repository_scope", "major") in {"major", "platform"}, "Invalid installed APK repository scope")
    major, version, _ = parse_tag(feed["release_tag"])
    repository = repository_url(feed.get("channel", "stable"), major, platform_version=(
        version if feed.get("repository_scope") == "platform" else None))
    require(feed["repository"] == repository
            and read_member(archive, members, "etc/apk/k2-unlocked.repositories") == (repository + "\n").encode(),
            "Incorrect installed APK repository")
    require(read_member(archive, members, "etc/apk/keys/k2-unlocked.rsa.pub") == PUBLIC_KEY.read_bytes(),
            "Incorrect installed APK trust anchor")
    records = read_member(archive, members, "lib/apk/db/installed", 32 * 1024 * 1024).decode().split("\n\n")
    installed = {}
    for record in records:
        fields = {line[:1]: line[2:] for line in record.splitlines() if line[1:2] == ":"}
        if "P" in fields and "V" in fields:
            installed[fields["P"]] = fields["V"]
    world = set(read_member(archive, members, "etc/apk/world").decode().splitlines())
    require(feed["packages"] and all(installed.get(name) == version and name in world
                                    for name, version in feed["packages"].items()),
            "APK package database or world state differs from approved feed")
    validate_apk_ownership(records, feed["packages"], members)
    validate_hardware_bus(archive, members, feed["packages"])
    model_digests = {}
    if BED_DEBRIS_MODEL in feed["packages"]:
        model_digests = validate_print_watch_model(archive, members, "bed-debris", "k2-plus-bed-debris")
    if FAILED_PRINT_MODEL in feed["packages"]:
        model_digests.update(validate_print_watch_model(archive, members, "failed-print", "failed-print"))
    require("usr/lib/k2-unlocked/creality-bridge/creality-bridge" in members,
            "Missing Bridge package runtime")
    return model_digests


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
            model_digests = validate_apk_state(archive, members)
        # Hash the descriptor we inspected and reject writes or replacement during validation.
        stream.seek(0)
        rootfs_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
        require(original == artifact_identity(os.fstat(stream.fileno())) ==
                artifact_identity(rootfs_tar.stat(follow_symlinks=False)),
                "Root filesystem changed during validation")
    receipt = {"schema": 1, "inputs_sha256": digest.decode().strip(), "rootfs_sha256": rootfs_sha256}
    if model_digests:
        receipt["model_sha256"] = model_digests
    return receipt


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
