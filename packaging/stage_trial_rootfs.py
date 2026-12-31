#!/usr/bin/env python3
"""Stage the complete root filesystem tar for the assembled trial."""

import argparse
from contextlib import ExitStack
import io
import json
import shutil
from pathlib import Path
import tarfile
import tempfile

import apk_feed
from prepare_ota import archive_path, check_payload_content, require
from trial_tree import Overlay, names, read_member
from verify_trial_inputs import ASSEMBLY_INPUTS_DIGEST, artifact_digest, manifest_digest, verify


STARTUP = ("k2-system", "k2-data-layout", "k2-network", "k2-application-settings", "k2-boot-cleanup")
SPLASH = "k2-bootsplash"
PRINT_WATCH = "k2-print-watch"
APPLICATIONS = ("klipper", "moonraker", "touchscreen", "camera")
APP_SERVICES = tuple("k2-" + name for name in APPLICATIONS) + ("k2-touchscreen-backend",)
DEFAULTS = "etc/k2-unlocked/defaults/"
LICENSE_ASSETS = Path(__file__).resolve().parents[1] / "assets/licenses"
LOG_COLLECTOR = Path(__file__).resolve().parent / "runtime/k2-logs"
LOG_COLLECTOR_TARGET = "usr/bin/k2-logs"


def encode(data):
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def copy_component(overlay, role, artifact):
    archive, members = artifact
    if role in ("fluidd", "mainsail"):
        prefix = f"var/www/{role}/"
        required = ("index.html",)
    else:
        prefix = f"usr/lib/k2-unlocked/{role}/"
        required = {
            "klipper": ("klippy/klippy.py", "klippy/chelper/c_helper.so", "klippy/.version"),
            "moonraker": ("moonraker/moonraker.py",),
            "camera": ("k2-camera",),
            "touchscreen": ("launch.py", "backend/service.py", "k2-unlocked-screen", "integration.json"),
        }[role]
    require(all(path in members and members[path].isfile() for path in required),
            f"Incomplete {role} payload")
    if role == "touchscreen":
        profile = json.loads(read_member(archive, members, "integration.json"))
        require(profile.get("profile") == "unlocked", "Touchscreen requires the K2 Unlocked action profile")
    for path, entry in members.items():
        destination = prefix + path
        archive_path(destination, web_assets=True)
        if role in ("fluidd", "mainsail") and path == "config.json":
            continue  # The K2 Config artifact owns web client configuration.
        if entry.isdir():
            overlay.ensure_directory(destination)
        else:
            require(entry.isfile(), f"Unsupported {role} payload member: {path}")
            with archive.extractfile(entry) as stream:
                check_payload_content(stream, destination, allow_reference_text=True)
            overlay.regular(destination, archive, entry)


CARTOGRAPHER_MODELS = ("cartographer-K2Plus.cfg", "cartographer-K2Pro.cfg")


def cartographer_settings(files):
    """Select one model overlay without installing both as runtime settings."""
    sources = [DEFAULTS + "klipper/" + name for name in CARTOGRAPHER_MODELS]
    if not any(source in files for source in sources):
        return []  # Older Config payloads have only the shared overlay.
    require(all(source in files for source in sources), "Missing Cartographer model default")
    require(DEFAULTS + "klipper/cartographer-macros.cfg" in files, "Missing Cartographer macros default")
    return [{"source": "klipper/cartographer-{model}.cfg", "target": "cartographer.cfg"}]


def settings_target(source):
    for prefix, name in (("touchscreen/", "touchscreen.cfg"),
                         ("camera/", "camera.cfg"),
                         ("creality-bridge/", "creality-bridge.cfg"),
                         ("creality-bridge/", "creality-bridge.json")):
        if source == prefix + name:
            return "k2-unlocked-services/" + name
    return source.removeprefix("klipper/").removeprefix("moonraker/")


def add_legacy_cartographer(overlay, members, checked_config):
    sources = [(model, "printer/klipper/models/cartographer-" + filename + ".cfg")
               for model, filename in (("K2Plus", "k2-plus"), ("K2Pro", "k2-pro"))]
    if not any(source in members for _, source in sources):
        return []
    files = set()
    for model, source in sources:
        destination = DEFAULTS + "klipper/cartographer-" + model + ".cfg"
        overlay.contents(destination, checked_config(source, destination))
        files.add(destination)
    if "printer/klipper/cartographer-macros.cfg" in members:
        files.add(DEFAULTS + "klipper/cartographer-macros.cfg")
    return cartographer_settings(files)


TIMELAPSE_SETTING = {"source": "timelapse/timelapse.cfg",
                     "target": "k2-unlocked-services/timelapse.cfg"}


def add_configuration(overlay, config, recorders=()):
    archive, members = config
    def checked_config(source, destination):
        destination = archive_path(destination, web_assets=True)
        data = read_member(archive, members, source)
        check_payload_content(io.BytesIO(data), destination, allow_reference_text=True)
        return data

    for service in APP_SERVICES:
        path = f"services/init.d/{service}"
        data = checked_config(path, f"etc/init.d/{service}")
        require(not any(legacy in data for legacy in (b"k2-provision", b"k2-storage", b"k2-startup-checker")),
                f"Config contains legacy startup dependencies: {path}")
        overlay.contents(f"etc/init.d/{service}", data, 0o755)

    mappings = [{"source": "klipper/{model}.cfg", "target": "printer.cfg"}]
    for model, filename in (("K2Plus", "k2-plus"), ("K2Pro", "k2-pro")):
        destination = f"{DEFAULTS}klipper/{model}.cfg"
        overlay.contents(destination, checked_config(f"printer/klipper/models/{filename}.cfg", destination))
    mappings.extend(add_legacy_cartographer(overlay, members, checked_config))
    for path, member in members.items():
        if (path.startswith("printer/klipper/") and path.count("/") == 2 and member.isfile()
                and path.endswith(".cfg")):
            relative = path.removeprefix("printer/")
            destination = DEFAULTS + relative
            overlay.contents(destination, checked_config(path, destination))
            mappings.append({"source": relative, "target": settings_target(relative)})
    for relative in ("moonraker/moonraker.conf", "camera/camera.cfg", "touchscreen/touchscreen.cfg"):
        overlay.contents(DEFAULTS + relative, checked_config("printer/" + relative, DEFAULTS + relative))
        mappings.append({"source": relative, "target": settings_target(relative)})
    mappings.append({"source": "print-watch/print-watch.cfg",
                     "target": "k2-unlocked-services/print-watch.cfg"})
    if recorders:
        mappings.append(TIMELAPSE_SETTING)
    overlay.contents(DEFAULTS + "settings.json", encode(mappings))

    for web in ("fluidd", "mainsail"):
        destination = f"var/www/{web}/config.json"
        overlay.contents(destination, checked_config(f"services/{web}/config.json", destination))
    nginx_config = "etc/nginx/http.d/k2-unlocked.conf"
    overlay.contents(nginx_config, checked_config("services/nginx/k2-unlocked.conf", nginx_config))
    for path, entry in members.items():
        if entry.isfile() and path.startswith("services/nginx/snippets/"):
            destination = "etc/nginx/" + path.removeprefix("services/nginx/")
            overlay.contents(destination, checked_config(path, destination))



SETTINGS_SCOPES = {"printer": "klipper", "moonraker": "moonraker", "camera": "camera",
                   "touchscreen": "touchscreen", "creality-bridge": "creality-bridge",
                   "print-watch": "print-watch", "timelapse": "timelapse"}


def packaged_settings(archive, members):
    """Use APK-owned mappings as the source of truth, or None for older feeds."""
    paths = {scope: DEFAULTS + "manifests/" + scope + ".json" for scope in SETTINGS_SCOPES}
    if not any(path in members for path in paths.values()):
        return None
    rows = []
    for scope, path in paths.items():
        if (scope in ("print-watch", "timelapse") and path not in members
                and DEFAULTS + f"{scope}/{scope}.cfg" not in members):
            continue
        require(path in members and members[path].isfile(), f"Missing package settings manifest: {scope}")
        entries = json.loads(read_member(archive, members, path))
        if scope == "timelapse":
            require(entries == [TIMELAPSE_SETTING], "Invalid timelapse settings mapping")
        prefix = SETTINGS_SCOPES[scope] + "/"
        require(isinstance(entries, list) and entries, f"Empty settings scope: {scope}")
        for row in entries:
            target = row.get("target", "")
            target_valid = ("/" not in target and target.endswith(".cfg")
                            if scope == "printer" else target == "moonraker.conf"
                            if scope == "moonraker" else target.startswith("k2-unlocked-services/"))
            require(set(row) == {"source", "target"}
                        and row["source"].startswith(prefix) and target_valid,
                        f"Invalid package settings scope: {scope}")
            for model in ("K2Plus", "K2Pro"):
                source = DEFAULTS + row["source"].replace("{model}", model)
                require(source in members and members[source].isfile(), f"Missing package default: {source}")
            rows.append(row)
    require(len({row["target"] for row in rows}) == len(rows), "Duplicate package settings targets")
    return rows


def add_apk_configuration(overlay, installed):
    archive, members = installed
    mappings = [{"source": "klipper/{model}.cfg", "target": "printer.cfg"}]
    for model in ("K2Plus", "K2Pro"):
        require(DEFAULTS + f"klipper/{model}.cfg" in members, f"Missing {model} package default")
    mappings.extend(cartographer_settings({path for path, entry in members.items() if entry.isfile()}))
    for path, entry in sorted(members.items()):
        if (path.startswith(DEFAULTS + "klipper/") and path.count("/") == 4
                and entry.isfile() and path.endswith(".cfg")
                and not path.endswith(tuple("/" + name for name in ("K2Plus.cfg", "K2Pro.cfg", *CARTOGRAPHER_MODELS)))):
            relative = path.removeprefix(DEFAULTS)
            mappings.append({"source": relative, "target": settings_target(relative)})
    for relative in ("moonraker/moonraker.conf", "touchscreen/touchscreen.cfg"):
        require(DEFAULTS + relative in members, f"Missing package default: {relative}")
        mappings.append({"source": relative, "target": settings_target(relative)})
    camera_models = (DEFAULTS + "camera/K2Plus.cfg", DEFAULTS + "camera/K2Pro.cfg")
    if any(path in members for path in camera_models):
        require(all(path in members and members[path].isfile() for path in camera_models),
                "Missing camera model default")
        mappings.append({"source": "camera/{model}.cfg", "target": "k2-unlocked-services/camera.cfg"})
    else:
        relative = "camera/camera.cfg"
        require(DEFAULTS + relative in members, f"Missing package default: {relative}")
        mappings.append({"source": relative, "target": settings_target(relative)})
    if DEFAULTS + "print-watch/print-watch.cfg" in members:
        mappings.append({"source": "print-watch/print-watch.cfg",
                         "target": "k2-unlocked-services/print-watch.cfg"})
    for relative in ("creality-bridge/creality-bridge.cfg", "creality-bridge/creality-bridge.json"):
        if DEFAULTS + relative in members:
            mappings.append({"source": relative, "target": settings_target(relative)})
            break
    if recorder_services(members):
        mappings.append(TIMELAPSE_SETTING)
    owned = packaged_settings(archive, members)
    if owned is not None:
        mappings = owned
    overlay.contents(DEFAULTS + "settings.json", encode(mappings))
    for path in (
        "etc/nginx/http.d/k2-unlocked.conf",
        "etc/nginx/snippets/k2-creality-print.conf",
        "etc/nginx/snippets/k2-proxy.conf",
        "etc/nginx/snippets/k2-web.conf",
    ):
        require(path in members and members[path].isfile(), f"Missing nginx package configuration: {path}")


def archive_kernel_modules(kernel, directory):
    archive, members = kernel
    manifest = json.loads(read_member(archive, members, "manifest.json"))
    require(manifest.get("model") == "shared", "A shared Platform kernel is required")
    member = members.get("modules.tar")
    require(member is not None and member.isfile(), "Kernel bundle is missing modules.tar")
    path = directory / "modules.tar"
    with archive.extractfile(member) as source, path.open("xb") as target:
        shutil.copyfileobj(source, target)
    require(artifact_digest(path) == manifest["files"]["modules.tar"], "Kernel module digest differs")
    return path, manifest["module_release"]


def recorder_services(entries):
    # Releases before the native recorder have neither file.
    if "etc/init.d/k2-timelapse" not in entries and "usr/sbin/k2-timelapse" not in entries:
        return ()
    require("etc/init.d/k2-timelapse" in entries and "usr/sbin/k2-timelapse" in entries,
            "Incomplete timelapse service")
    path = DEFAULTS + TIMELAPSE_SETTING["source"]
    require(path in entries and entries[path].isfile(), "Missing timelapse configuration")
    return ("k2-timelapse",)


def add_startup_services(overlay, sources, *, apk_managed=False):
    if not apk_managed:
        services, entries = sources["platform-services"]
        recorders = recorder_services(entries)
        if recorders:
            path = DEFAULTS + TIMELAPSE_SETTING["source"]
            overlay.regular(path, services, entries[path], 0o644)
        for service in (*STARTUP, SPLASH, PRINT_WATCH, *recorders):
            for parent in ("usr/sbin", "etc/init.d"):
                path = f"{parent}/{service}"
                overlay.regular(path, services, entries[path], 0o755)
        for path, mode in (("etc/k2-unlocked/defaults/print-watch/print-watch.cfg", 0o644),
                           ("usr/lib/k2-unlocked/print-watch/runner", 0o755)):
            overlay.regular(path, services, entries[path], mode)
        splash_asset = "usr/share/k2-unlocked/boot-splash.gif"
        overlay.regular(splash_asset, services, entries[splash_asset], 0o644)
        ssh_prepare = "etc/init.d/k2-ssh-prepare"
        overlay.regular(ssh_prepare, services, entries[ssh_prepare], 0o755)
    overlay.link(f"etc/runlevels/boot/{SPLASH}", f"/etc/init.d/{SPLASH}")
    tools, tool_entries = sources["platform-tools"]
    overlay.contents("etc/init.d/dropbear",
                     read_member(tools, tool_entries, "platform/slot-trial/dropbear"), 0o755)


def account_ids(archive, members, path):
    rows = read_member(archive, members, path).decode().splitlines()
    return {fields[0]: int(fields[2]) for fields in (row.split(":") for row in rows)}


def networking_configuration(members):
    ready = members.get("usr/libexec/k2-unlocked/network-ready")
    require(ready is not None and ready.isfile() and ready.mode & 0o111,
            "Platform archive is missing the executable network startup guard")
    return ('rc_after=k2-network\ncfgfile=/run/k2-unlocked/interfaces\n'
            'start_pre() { /usr/libexec/k2-unlocked/network-ready "$cfgfile"; }\n')


def configure_platform(overlay, platform, platform_services, *, apk_managed=False):
    base, members = platform
    services, entries = platform_services
    groups = account_ids(base, members, "etc/group")
    layout_path = "etc/k2-unlocked/data-layout.json"
    if apk_managed:
        require("etc/k2-unlocked/data-layout-assembled.json" in members, "Missing assembled data layout")
        overlay.contents("etc/conf.d/k2-data-layout",
                         b'layout_manifest=/etc/k2-unlocked/data-layout-assembled.json\n')
    else:
        overlay.contents(layout_path, read_member(services, entries, "etc/k2-unlocked/data-layout-assembled.json"))
    overlay.contents("etc/k2-unlocked/root-password.sha512",
                     read_member(base, members, "etc/k2-unlocked/default-root.sha512"), 0o600)
    interfaces = "etc/k2-unlocked/network/interfaces"
    if not apk_managed:
        overlay.contents(interfaces, read_member(services, entries, interfaces))
    for service, text in {
        "k2-network": "wifi_enabled=true\n",
        SPLASH: "display_gid=27\n",
        "k2-system": (f"socket_gid={groups['touchscreen']}\n"
                      f"service_socket_gid={groups['moonraker']}\n"
                      "approved_services=k2-klipper,k2-creality-bridge,dropbear\n"
                      "moonraker_services=k2-camera,k2-creality-bridge,k2-klipper,k2-moonraker,k2-print-watch\n"
                      "apk_stable_base_url=https://k2unlocked.org/apk\n"
                      "apk_alpha_base_url=https://dev.k2unlocked.org/alpha\n"
                      "apk_beta_base_url=https://dev.k2unlocked.org/beta\n"
                      "firmware_stable_url=https://k2unlocked.org/firmware/latest.json\n"
                      "firmware_alpha_url=https://dev.k2unlocked.org/firmware/alpha/latest.json\n"
                      "firmware_beta_url=https://dev.k2unlocked.org/firmware/beta/latest.json\n"),
        "networking": networking_configuration(members),
    }.items():
        overlay.contents(f"etc/conf.d/{service}", text.encode())
    dropbear_config = "etc/conf.d/dropbear"
    dropbear_defaults = read_member(base, members, dropbear_config)
    require(not any(line.strip().startswith(b"rc_need=") for line in dropbear_defaults.splitlines()),
            "Platform already declares Dropbear runtime dependencies")
    overlay.contents(dropbear_config, dropbear_defaults.rstrip(b"\n") + b"\nrc_need=k2-ssh-prepare\n")
    overlay.contents("etc/rc.conf", read_member(base, members, "etc/rc.conf") + b'\nrc_logger="YES"\n')
    # The Platform mounts /var/log on tmpfs, so the image cannot supply
    # nginx's log directory as a persistent filesystem entry.
    nginx_init_path = "etc/init.d/nginx"
    nginx_init = read_member(base, members, nginx_init_path)
    nginx_start = b"start_pre() {\n"
    require(nginx_init.count(nginx_start) == 1, "Unexpected nginx OpenRC startup hook")
    overlay.contents(nginx_init_path, nginx_init.replace(
        nginx_start,
        nginx_start + b"\tcheckpath --directory --mode 0755 /var/log/nginx || return 1\n",
    ), 0o755)
    nginx_config = "etc/conf.d/nginx"
    nginx_defaults = read_member(base, members, nginx_config)
    if not any(line.strip().startswith(b"rc_need=") for line in nginx_defaults.splitlines()):
        nginx_defaults = nginx_defaults.rstrip(b"\n") + b'\nrc_need="k2-data-layout"\n'
    overlay.contents(nginx_config, nginx_defaults)
    require(f"etc/init.d/{PRINT_WATCH}" in (members if apk_managed else entries),
            f"Missing required service: {PRINT_WATCH}")
    recorders = recorder_services(members if apk_managed else entries)
    if apk_managed:
        overlay.link("etc/runlevels/default/k2-creality-bridge", "/etc/init.d/k2-creality-bridge")
    for service in (*STARTUP, *APP_SERVICES, PRINT_WATCH, *recorders, "dropbear", "nginx"):
        overlay.link(f"etc/runlevels/default/{service}", f"/etc/init.d/{service}")
    return {"etc/init.d/dropbear", dropbear_config, "etc/rc.conf", nginx_init_path, nginx_config}


def add_kernel_modules(overlay, kernel, directory, stack):
    modules_path, release = archive_kernel_modules(kernel, directory)
    modules = stack.enter_context(tarfile.open(modules_path))
    for path, entry in names(modules).items():
        require(path == f"lib/modules/{release}" or path.startswith(f"lib/modules/{release}/"),
                f"Unexpected kernel module member: {path}")
        if entry.isdir():
            overlay.ensure_directory(path)
        else:
            overlay.regular(path, modules, entry)


def add_license_assets(overlay):
    require(LICENSE_ASSETS.is_dir() and not LICENSE_ASSETS.is_symlink(),
            "Missing firmware license directory: assets/licenses")
    paths = sorted(LICENSE_ASSETS.rglob("*"))
    require(any(path.is_file() for path in paths), "Firmware license directory is empty")
    for path in paths:
        destination = "usr/share/licenses/" + path.relative_to(LICENSE_ASSETS).as_posix()
        archive_path(destination)
        require(not path.is_symlink(), f"Firmware license must not be a symlink: {path.name}")
        if path.is_dir():
            overlay.ensure_directory(destination)
        else:
            require(path.is_file(), f"Expected a regular firmware license file: {path.name}")
            overlay.contents(destination, path.read_bytes())


def assemble(manifest, artifact_dir, output, *, ssh_startup_report=False, firmware_version=None):
    paths = verify(manifest, artifact_dir)
    output = output.absolute()
    require(not output.exists() and not output.is_symlink(), "Staged rootfs output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch, ExitStack() as stack:
        directory = Path(scratch)
        sources = {}
        apk_managed = manifest["schema"] == 2
        if apk_managed:
            installed = directory / "installed.tar"
            feed_manifest, repository, approved = apk_feed.install(
                paths["platform"], paths["apk-feed"], installed, directory)
            paths["platform"] = installed
        for role, path in paths.items():
            if role == "apk-feed":
                continue
            archive = stack.enter_context(tarfile.open(path, "r:*"))
            sources[role] = archive, names(archive)
        base, members = sources["platform"]
        if apk_managed:
            for path, member in members.items():
                member.name = path
        overlay = Overlay()
        overlay.contents(LOG_COLLECTOR_TARGET, LOG_COLLECTOR.read_bytes(), 0o755)
        overlay.contents(ASSEMBLY_INPUTS_DIGEST, (manifest_digest(manifest) + "\n").encode())
        if firmware_version:
            from firmware_version import FIRMWARE_TAG
            require(FIRMWARE_TAG.fullmatch('v' + firmware_version), 'Invalid firmware version')
            overlay.contents("etc/k2-unlocked/firmware-version", (firmware_version + "\n").encode())
        if apk_managed:
            add_apk_configuration(overlay, sources["platform"])
            # Fresh installs default on. Do not ship this setting in an APK:
            # the full-upgrade confirmation restores the previous preference.
            overlay.contents("etc/k2-unlocked/automatic-packages", b"on\n", 0o600)
            overlay.contents("etc/k2-unlocked/apk-feed.json", encode({
                "release_tag": approved["release_tag"], "sha256": approved["sha256"],
                "repository": repository,
                "channel": feed_manifest.get("candidate_channel", "stable"),
                "repository_scope": feed_manifest.get("repository_scope", "major"),
                "packages": {name: entry["version"] for name, entry in feed_manifest["packages"].items()},
            }))
        else:
            for role in (*APPLICATIONS, "fluidd", "mainsail"):
                copy_component(overlay, role, sources[role])
            add_configuration(overlay, sources["config"], recorder_services(sources["platform-services"][1]))
        add_license_assets(overlay)
        add_startup_services(overlay, sources, apk_managed=apk_managed)
        if ssh_startup_report:
            overlay.contents("etc/conf.d/k2-ssh-prepare", b"ssh_report=true\n")
        replacements = configure_platform(overlay, sources["platform"],
                                          sources["platform"] if apk_managed else sources["platform-services"],
                                          apk_managed=apk_managed)
        add_kernel_modules(overlay, sources["kernel"], directory, stack)

        image = directory / "rootfs.tar"
        overlay.write(image, base, members, replacements)
        output.hardlink_to(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--firmware-version")
    parser.add_argument("--ssh-startup-report", action="store_true",
                        help="Save the latest SSH provisioning result on UDISK")
    args = parser.parse_args()
    try:
        assemble(json.loads(args.manifest.read_text()), args.artifacts, args.output,
                 ssh_startup_report=args.ssh_startup_report, firmware_version=args.firmware_version)
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        parser.exit(1, f"Root filesystem staging failed: {error}\n")


if __name__ == "__main__":
    main()
