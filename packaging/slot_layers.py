"""Split the validated APK installation without extracting it on the host."""

from copy import copy
import json
from pathlib import PurePosixPath
import tarfile

from prepare_ota import require
from trial_tree import names, read_member
from validate_trial_rootfs import validate_apk_ownership


def check_log_storage(source, members):
    fstab = read_member(source, members, "etc/fstab").decode().splitlines()
    mounts = [line.split() for line in fstab if line.split() and not line.lstrip().startswith("#")]
    require(any(row[1:3] == ["/var/log", "tmpfs"] for row in mounts), "Expected RAM-backed /var/log")
    for service in ("klipper", "moonraker"):
        script = read_member(source, members, f"etc/init.d/k2-{service}").decode()
        require("mountpoint -q /mnt/UDISK" in script
                and f"{service}_data:=/mnt/UDISK/.k2-unlocked/printer_data" in script
                and f"{service}_logs:=${service}_data/logs/{service}" in script
                and f"-l ${service}_logs/" in script, f"Expected guarded UDISK logging for {service}")


def writable_paths(source, members):
    feed = json.loads(read_member(source, members, "etc/k2-unlocked/apk-feed.json"))
    records = read_member(source, members, "lib/apk/db/installed", 32 * 1024 * 1024).decode().split("\n\n")
    paths = validate_apk_ownership(records, feed["packages"], members)
    require(paths, "No installed K2 package files found")
    paths.add("etc/apk/world")
    paths.update(path for path in members if path.startswith("lib/apk/db/"))
    return paths


def add_entry(source, target, entry, name):
    item = copy(entry)
    item.name = name
    item.pax_headers = dict(entry.pax_headers)
    item.pax_headers.pop("path", None)
    if item.isfile():
        with source.extractfile(entry) as stream:
            target.addfile(item, stream)
    else:
        target.addfile(item)


def overlay_dirs(target, members, paths):
    for name, mode in (("upper", 0o755), ("work", 0o700)):
        entry = tarfile.TarInfo(name)
        entry.type, entry.mode = tarfile.DIRTYPE, mode
        target.addfile(entry)
    parents = {str(parent) for path in paths for parent in PurePosixPath(path).parents if str(parent) != "."}
    for path in sorted(parents):
        require(path in members and members[path].isdir(), f"Missing overlay parent directory: {path}")
        add_entry(None, target, members[path], "upper/" + path)


def split_rootfs(rootfs, work):
    lower = work / "platform.tar"
    upper = work / "writable.tar"
    with tarfile.open(rootfs) as source, tarfile.open(lower, "w") as base, tarfile.open(upper, "w") as overlay:
        members = names(source)
        check_log_storage(source, members)
        paths = writable_paths(source, members)
        overlay_dirs(overlay, members, paths)
        for path, entry in members.items():
            if entry.islnk():
                require(path not in paths and str(PurePosixPath(entry.linkname)) not in paths,
                        f"Unsupported APK hard link: {path}")
            if path in paths:
                require(entry.isfile() or entry.issym(), f"Unsupported writable entry: {path}")
                add_entry(source, overlay, entry, "upper/" + path)
            else:
                add_entry(source, base, entry, path)
    return lower, upper
