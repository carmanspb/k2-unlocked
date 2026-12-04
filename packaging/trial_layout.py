"""Construct the assembled trial's managed storage layout."""

import json


APPLICATIONS = ("klipper", "moonraker", "touchscreen", "camera")


def assembled_layout(raw, users, groups):
    layout = json.loads(raw)
    entries = {}
    for entry in layout["directories"]:
        tag = entry.get("application")
        if tag and tag not in APPLICATIONS:
            continue
        path = entry["path"].removeprefix(".k2-unlocked").lstrip("/")
        if path == "system/creality-bridge-state":
            continue
        entries[path] = entry

    def directory(path, mode, user="root", group="root"):
        entry = entries.setdefault(path, {"path": ".k2-unlocked" + ("/" + path if path else "")})
        entry.update(mode=mode, uid=users[user], gid=groups[group])

    directory("", "0711")
    directory("printer_data", "0755", "moonraker", "moonraker")
    for path in ("printer_data/config", "printer_data/config/printer"):
        directory(path, "2770", "moonraker", "k2-config")
    for app in APPLICATIONS:
        directory(f"printer_data/config/printer/{app}", "2770", app, "k2-config")
    for app in ("klipper", "moonraker"):
        directory(f"printer_data/logs/{app}", "0750", app, app)
    directory("printer_data/config/backups", "0750", "root", "k2-config")
    directory("printer_data/database", "0700", "moonraker", "moonraker")
    directory("printer_data/state", "0700", "klipper", "klipper")
    directory("printer_data/logs", "2770", "root", "k2-config")
    for path in ("cache", "scratch"):
        directory(path, "0755")
    directory("cache/touchscreen", "0750", "touchscreen", "touchscreen")
    directory("cache/touchscreen/thumbnails", "0750", "touchscreen", "touchscreen")
    directory("scratch/nginx", "0700", "nginx", "nginx")
    directory("scratch/timelapse", "0700", "moonraker", "moonraker")
    layout["directories"] = list(entries.values())
    return layout
