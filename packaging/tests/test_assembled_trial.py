import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from bundle_assembled_trial import INSTALLER_SOURCES, SWITCH_SOURCE
from pack_trial_slot import PACKER
from stage_trial_rootfs import APP_SERVICES, STARTUP, assemble
import apk_feed
import validate_trial_rootfs
from verify_trial_inputs import REPOSITORIES, artifact_digest

class ApkOwnershipTests(unittest.TestCase):
    def test_rejects_non_root_apk_metadata_and_extracted_file(self):
        path = "etc/init.d/k2-fixture"
        member = tarfile.TarInfo(path)
        records = ["P:k2-fixture\nV:1.0.0-r0\nF:etc/init.d\nM:0:0:755\nR:k2-fixture\na:0:0:755"]
        validate_trial_rootfs.validate_apk_ownership(records, {"k2-fixture"}, {path: member})
        member.uid = 65534
        with self.assertRaisesRegex(ValueError, "not root-owned"):
            validate_trial_rootfs.validate_apk_ownership(records, {"k2-fixture"}, {path: member})
        member.uid = 0
        with self.assertRaisesRegex(ValueError, "Non-root ownership"):
            validate_trial_rootfs.validate_apk_ownership(
                [records[0].replace("a:0:0:755", "a:65534:65534:755")], {"k2-fixture"}, {path: member})


ARM_ELF = b"\x7fELF\x01\x01" + bytes(12) + b"\x28\x00"
SERVICE = b"#!/sbin/openrc-run\n"
# Simulate Platform's external packer contract without a cross-toolchain.
PACKER_FIXTURE = b"""
import argparse, json, struct, tarfile
parser = argparse.ArgumentParser()
for arg in ('rootfs-tar', 'output', 'cc'):
    parser.add_argument('--'+arg, required=True)
args = parser.parse_args()
with tarfile.open(args.rootfs_tar) as settings:
    assert 'etc/k2-unlocked/defaults/settings.json' in settings.getnames()
with open(args.output, 'xb') as slot:
    slot.truncate(300 * 1024 * 1024)
    slot.seek(1028)
    slot.write(struct.pack('<I', 300 * 1024))
    slot.seek(1080)
    slot.write(b'\\x53\\xef')
print(json.dumps({'layout':'squashfs-overlay'}))
"""


INSTALLER_FIXTURE = b"""
import tarfile
README_TEXT = "# fixture README"
def installer_source(root):
    return "# fixture standalone installer"
def cleanup_source(root):
    return "# fixture installation cleanup"
def switch_source(root):
    return (root / "platform/slot-trial/k2-switch.py").read_text()
def export_licenses(rootfs, destination):
    destination.mkdir()
    with tarfile.open(rootfs) as archive:
        for item in archive:
            prefix = "usr/share/licenses/"
            if item.isfile() and item.name.startswith(prefix):
                target = destination / item.name[len(prefix):]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(item).read())
"""


def archive(output, files, modes=None):
    with tarfile.open(output, "w") as tar:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            if isinstance(data, str):
                entry.type = tarfile.SYMTYPE
                entry.linkname = data
                tar.addfile(entry)
                continue
            entry.size = len(data)
            entry.mode = (modes or {}).get(name, 0o755)
            tar.addfile(entry, io.BytesIO(data))


def platform_files():
    accounts = ("root", "klipper", "moonraker", "touchscreen", "camera", "nginx", "k2-config")
    ids = "".join(f"{name}:x:{uid}:\n" for uid, name in enumerate(accounts)).encode()
    return {
        "usr/libexec/k2-unlocked/video-device": SERVICE,
        "usr/libexec/k2-unlocked/serial-device": SERVICE,
        "etc/mdev.conf": (b"-video[0-9]+ root:video 0660 */usr/libexec/k2-unlocked/video-device\n"
                          b"-ttyACM[0-9]+ root:dialout 0660 */usr/libexec/k2-unlocked/serial-device\n"),
        "etc/passwd": ids, "etc/group": ids, "etc/rc.conf": b"# fixture\n",
        "etc/k2-unlocked/default-root.sha512": b"fixture\n",
        "usr/libexec/k2-unlocked/network-ready": b"#!/bin/sh\nexit 0\n",
        "etc/init.d/nginx": SERVICE + b"start_pre() {\n}\n",
        "etc/init.d/dropbear": SERVICE, "etc/conf.d/nginx": b"# fixture\n",
        "etc/conf.d/dropbear": b'DROPBEAR_OPTS=""\n',
    }


def config_files():
    files = {f"services/init.d/{service}": SERVICE for service in APP_SERVICES}
    files.update({name: b"# fixture\n" for name in (
        "printer/klipper/models/k2-plus.cfg", "printer/klipper/models/k2-pro.cfg",
        "printer/klipper/cfs.cfg", "printer/moonraker/moonraker.conf",
        "printer/camera/camera.cfg", "printer/touchscreen/touchscreen.cfg",
        "services/fluidd/config.json", "services/mainsail/config.json",
        "services/nginx/k2-unlocked.conf",
    )})
    return files


def module_files():
    root = "lib/modules/fixture/"
    drivers = ("brcmfmac", "brcmutil", "cfg80211", "aic8800_bsp", "aic8800_fdrv")
    files = {root + name + ".ko": ARM_ELF + b"vermagic=fixture ARMv7" for name in drivers}
    files[root + "modules.dep"] = "".join(name + ".ko:\n" for name in drivers).encode()
    files[root + "modules.alias"] = b"alias sdio:c07vC8A1d0082 aic8800_bsp\n"
    return files


class HardwarePayload(unittest.TestCase):
    def test_partial_and_wrong_release_drivers(self):
        for name, message in (("aic8800_fdrv", "Missing or duplicate"), ("brcmfmac", "Wrong kernel")):
            files = {**platform_files(), **module_files()}
            path = "lib/modules/fixture/" + name + ".ko"
            if name == "brcmfmac":
                files[path] = ARM_ELF + b"vermagic=other ARMv7"
            else:
                del files[path]
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "fixture.tar"
                archive(output, files)
                with tarfile.open(output) as staged, self.assertRaisesRegex(ValueError, message):
                    validate_trial_rootfs.validate_hardware(staged, validate_trial_rootfs.names(staged))


def kernel_files(directory):
    modules = directory / "modules.tar"
    archive(modules, module_files())
    boot = b"ANDROID!".ljust(16 * 1024 * 1024, b"\0")
    manifest = {
        "model": "shared", "module_release": "fixture", "boot_image": "boot.img",
        "files": {"modules.tar": artifact_digest(modules), "boot.img": hashlib.sha256(boot).hexdigest()},
    }
    return {"manifest.json": json.dumps(manifest).encode(), "boot.img": boot, "modules.tar": modules.read_bytes()}


def fixture_manifest(directory):
    services = {f"etc/init.d/{name}": SERVICE for name in STARTUP}
    services["etc/init.d/k2-ssh-prepare"] = SERVICE
    services["etc/init.d/k2-bootsplash"] = SERVICE
    services["etc/init.d/k2-timelapse"] = SERVICE
    services["etc/k2-unlocked/defaults/timelapse/timelapse.cfg"] = b"[timelapse]\n"
    services["usr/sbin/k2-timelapse"] = ARM_ELF
    services["etc/init.d/k2-print-watch"] = SERVICE
    services["usr/sbin/k2-print-watch"] = ARM_ELF
    services["etc/k2-unlocked/defaults/print-watch/print-watch.cfg"] = b'[print_watch]\nenabled=false\n'
    services["usr/lib/k2-unlocked/print-watch/runner"] = ARM_ELF
    services["usr/sbin/k2-bootsplash"] = ARM_ELF
    services["usr/share/k2-unlocked/boot-splash.gif"] = b"GIF89a"
    services.update({f"usr/sbin/{name}": ARM_ELF for name in STARTUP})
    manifest_path = "etc/k2-unlocked/data-layout-assembled.json"
    modes = {
        "printer_data/config": "2770",
        "printer_data/upload-tmp": "2770",
        "printer_data/config/k2-unlocked-services": "2770",
        "system/platform/private": "0700",
        "printer_data/database": "0700",
        "scratch/nginx": "0700",
    }
    services[manifest_path] = json.dumps({
        "directories": [{"path": ".k2-unlocked/" + path, "mode": mode}
                        for path, mode in modes.items()] + [
            {"path": ".k2-unlocked/printer_data/config/backups", "mode": "3770",
             "user": "root", "group": "k2-config"},
        ],
    }).encode()
    services["etc/k2-unlocked/network/interfaces"] = b"auto lo\niface lo inet loopback\n"
    trial_scripts = dict.fromkeys((*INSTALLER_SOURCES, *(
        "platform/slot-trial/" + name for name in (
            "k2-trial-storage", "trial-storage", "k2-trial-report", "trial-report", "dropbear",
        )
    )), SERVICE)
    components = {
        "platform": platform_files(), "kernel": kernel_files(directory),
        "platform-tools": {**trial_scripts, SWITCH_SOURCE: b"# fixture slot switcher", PACKER: PACKER_FIXTURE,
                           "platform/build/support/installer_bundle.py": INSTALLER_FIXTURE},
        "platform-services": services, "config": config_files(),
        "klipper": {"klippy/klippy.py": b"# fixture", "klippy/.version": b"fixture",
                    "klippy/chelper/c_helper.so": ARM_ELF},
        "moonraker": {"moonraker/moonraker.py": b"# fixture"}, "camera": {"k2-camera": ARM_ELF},
        "touchscreen": {"launch.py": b"# fixture", "backend/service.py": b"# fixture",
                        "k2-unlocked-screen": ARM_ELF, "integration.json": b'{"profile":"unlocked"}'},
        "fluidd": {"index.html": b"<html>"}, "mainsail": {"index.html": b"<html>"},
    }
    artifacts = {}
    for role, repository in REPOSITORIES.items():
        path = directory / (role + ".tar")
        archive(path, components[role])
        artifacts[role] = {"repository": "fixture/" + repository, "branch": "develop",
                           "revision": "a" * 40, "filename": path.name, "sha256": artifact_digest(path)}
    manifest = directory / "inputs.json"
    manifest.write_text(json.dumps({"schema": 1, "artifacts": artifacts}))
    return ("--manifest", manifest, "--artifacts", directory)


class AssembledTrial(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def command(self, script, *args):
        result = subprocess.run([sys.executable, SCRIPTS / (script + ".py"), *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def stage(self, *options):
        inputs = fixture_manifest(self.root)
        rootfs = self.root / "rootfs.tar"
        self.command("stage_trial_rootfs", *inputs, "--output", rootfs, *options)
        return inputs, rootfs

    def test_assembly_rejects_platform_without_network_startup_guard(self):
        inputs = fixture_manifest(self.root)
        manifest_path = self.root / 'inputs.json'
        manifest = json.loads(manifest_path.read_text())
        data = platform_files()
        del data['usr/libexec/k2-unlocked/network-ready']
        platform = self.root / manifest['artifacts']['platform']['filename']
        archive(platform, data)
        manifest['artifacts']['platform']['sha256'] = artifact_digest(platform)
        manifest_path.write_text(json.dumps(manifest))
        result = subprocess.run([sys.executable, SCRIPTS / 'stage_trial_rootfs.py',
                                 *map(str, inputs), '--output', str(self.root / 'rootfs.tar')],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('network startup guard', result.stderr)

    def test_cli_assembles_validates_packs_and_bundles(self):
        inputs, rootfs = self.stage()
        licenses = SCRIPTS.parent / "assets/licenses"
        sources = sorted(path for path in licenses.rglob("*") if path.is_file())
        self.assertTrue(sources)
        with tarfile.open(rootfs) as staged:
            collector = staged.getmember("usr/bin/k2-logs")
            self.assertEqual(collector.mode, 0o755)
            self.assertEqual(staged.extractfile(collector).read(),
                             (SCRIPTS / "runtime/k2-logs").read_bytes())
            members = validate_trial_rootfs.names(staged)
            del members["usr/bin/k2-logs"]
            with self.assertRaisesRegex(ValueError, "Missing executable log collector"):
                validate_trial_rootfs.validate_payloads(staged, members)
            self.assertNotIn("etc/runlevels/boot/k2-trial-report", staged.getnames())
            self.assertNotIn("etc/init.d/k2-trial-report", staged.getnames())
            self.assertNotIn("etc/init.d/k2-trial-storage", staged.getnames())
            self.assertEqual(staged.getmember("etc/runlevels/default/k2-boot-cleanup").linkname,
                             "/etc/init.d/k2-boot-cleanup")
            self.assertEqual(staged.getmember("etc/runlevels/boot/k2-bootsplash").linkname,
                             "/etc/init.d/k2-bootsplash")
            self.assertNotIn("etc/conf.d/k2-ssh-prepare", staged.getnames())
            self.assertEqual(staged.extractfile("etc/conf.d/dropbear").read(),
                             b'DROPBEAR_OPTS=""\nrc_need=k2-ssh-prepare\n')
            network = staged.extractfile("etc/conf.d/k2-network").read()
            self.assertIn(b"wifi_enabled=true\n", network)
            startup = staged.extractfile("etc/conf.d/networking").read()
            self.assertIn(b"rc_after=k2-network\n", startup)
            self.assertNotIn(b"rc_need=", startup)
            self.assertIn(b'network-ready "$cfgfile"', startup)
            self.assertNotIn(b"ssh_enabled=true", network)
            system = staged.extractfile("etc/conf.d/k2-system").read()
            self.assertIn(b"service_socket_gid=", system)
            self.assertIn(b"approved_services=k2-klipper,k2-creality-bridge,dropbear\n", system)
            self.assertIn(b"moonraker_services=k2-camera,k2-creality-bridge,k2-hardware-bus,k2-klipper,k2-moonraker,k2-print-watch\n", system)
            for setting in (
                b"apk_stable_base_url=https://k2unlocked.org/apk",
                b"apk_alpha_base_url=https://dev.k2unlocked.org/alpha",
                b"apk_beta_base_url=https://dev.k2unlocked.org/beta",
                b"firmware_stable_url=https://k2unlocked.org/firmware/latest.json",
                b"firmware_alpha_url=https://dev.k2unlocked.org/firmware/alpha/latest.json",
                b"firmware_beta_url=https://dev.k2unlocked.org/firmware/beta/latest.json",
            ):
                self.assertEqual(system.splitlines().count(setting), 1)
            interfaces = staged.extractfile("etc/k2-unlocked/network/interfaces").read()
            self.assertEqual(interfaces, b"auto lo\niface lo inet loopback\n")
            for path in sources:
                destination = "usr/share/licenses/" + path.relative_to(licenses).as_posix()
                with self.subTest(license=destination):
                    self.assertEqual(staged.getmember(destination).mode, 0o644)
                    self.assertEqual(staged.extractfile(destination).read(), path.read_bytes())
        receipt = self.root / "validated.json"
        self.command("validate_trial_rootfs", "--rootfs-tar", rootfs, "--output", receipt)
        slot = self.root / "rootfs.ext4"
        packed = self.command("pack_trial_slot", *inputs, "--rootfs-tar", rootfs,
                              "--receipt", receipt, "--cc", sys.executable, "--output", slot)
        pack_receipt = self.root / "packed.json"
        pack_receipt.write_text(packed)
        output = self.root / "trial.zip"
        self.command("bundle_assembled_trial", *inputs, "--slot", slot,
                     "--receipt", pack_receipt, "--rootfs-tar", rootfs, "--output", output)
        with zipfile.ZipFile(output) as bundled:
            manifest = json.loads(bundled.read("manifest.json"))
            self.assertEqual(manifest["layout"], "squashfs-overlay")
            self.assertEqual(manifest["models"], ["k2-plus", "k2-pro"])
            self.assertIn("assembly_inputs", manifest)
            self.assertEqual(manifest["files"]["rootfs.ext4"], artifact_digest(slot))
            with bundled.open("rootfs.ext4") as image:
                self.assertEqual(hashlib.file_digest(image, "sha256").hexdigest(),
                                 manifest["files"]["rootfs.ext4"])
            self.assertIn("k2-install.py", bundled.namelist())
            self.assertEqual(bundled.read("k2-switch.py"), b"# fixture slot switcher")
            self.assertIn("README.md", bundled.namelist())
            self.assertEqual(bundled.read("k2-cleanup.py"), b"# fixture installation cleanup")
            self.assertFalse(any(name.startswith("support/") for name in bundled.namelist()))
            for path in sources:
                self.assertEqual(bundled.read("licenses/" + path.relative_to(licenses).as_posix()), path.read_bytes())

    def test_apk_assembly_preserves_package_ownership_and_provisioning(self):
        fixture_manifest(self.root)
        manifest = json.loads((self.root / "inputs.json").read_text())
        artifacts = {role: manifest["artifacts"][role]
                     for role in ("platform", "kernel", "platform-tools")}
        bundle = self.root / "feed.tar.gz"
        bundle.write_bytes(b"fixture approved feed")
        artifacts["apk-feed"] = {"repository": "carmanspb/k2-unlocked-package-feed",
                                 "branch": "main", "revision": "b" * 40,
                                 "sha256": artifact_digest(bundle), "filename": bundle.name}
        manifest = {"schema": 2, "artifacts": artifacts}
        files = platform_files()
        with tarfile.open(self.root / "platform-services.tar") as services:
            for entry in services:
                files[entry.name] = services.extractfile(entry).read()
        files["etc/k2-unlocked/data-layout.json"] = b"original package data-layout file"
        for path in ("etc/nginx/http.d/k2-unlocked.conf", "etc/nginx/snippets/k2-creality-print.conf",
                     "etc/nginx/snippets/k2-proxy.conf", "etc/nginx/snippets/k2-web.conf"):
            files[path] = b"# package-owned nginx config"

        files.update({
            "etc/init.d/" + name: SERVICE for name in APP_SERVICES
        })
        files.update({
            "etc/init.d/k2-creality-bridge": SERVICE,
            "etc/init.d/k2-timelapse": SERVICE,
            "usr/sbin/k2-timelapse": ARM_ELF,
            "etc/k2-unlocked/defaults/timelapse/timelapse.cfg": b"[timelapse]\n",
            "etc/init.d/k2-print-watch": SERVICE,
            "etc/k2-unlocked/defaults/print-watch/print-watch.cfg": b'[print_watch]\nenabled=false\n',
            "usr/lib/k2-unlocked/print-watch/runner": ARM_ELF,
            "usr/lib/k2-unlocked/creality-bridge/creality-bridge": ARM_ELF,
            "usr/lib/k2-unlocked/klipper/klippy/chelper/c_helper.so": ARM_ELF,
            "usr/lib/k2-unlocked/camera/k2-camera": ARM_ELF,
            "usr/lib/k2-unlocked/touchscreen/k2-unlocked-screen": ARM_ELF,
            "var/www/fluidd/index.html": b"<html>", "var/www/fluidd/config.json": b"{}",
            "var/www/mainsail/index.html": b"<html>", "var/www/mainsail/config.json": b"{}",
        })
        for name in ("klipper/K2Plus.cfg", "klipper/K2Pro.cfg", "klipper/cfs.cfg",
                     "moonraker/moonraker.conf", "camera/camera.cfg", "touchscreen/touchscreen.cfg"):
            files["etc/k2-unlocked/defaults/" + name] = b"# fixture"
        import hashlib

        packages = apk_feed.EXPECTED_PACKAGES | {apk_feed.BED_DEBRIS_MODEL, apk_feed.FAILED_PRINT_MODEL}
        model_files = {"bed-debris.param": b"verified graph", "bed-debris.bin": b"verified weights"}
        model_dir = "usr/share/k2-unlocked/print-watch/"
        checksums = {name: hashlib.sha256(data).hexdigest() for name, data in model_files.items()}
        files.update({model_dir + name: data for name, data in model_files.items()})
        files[model_dir + "bed-debris-manifest.json"] = json.dumps({
            "schema": 1,
            "model_id": "k2-plus-bed-debris",
            "assets": {name: {"bytes": len(data), "sha256": checksums[name]}
                       for name, data in model_files.items()},
        }).encode()
        failed = {"failed-print.param": b"graph", "failed-print.bin": b"weights"}
        checksums.update({name: hashlib.sha256(data).hexdigest() for name, data in failed.items()})
        files.update({model_dir + name: data for name, data in failed.items()})
        files[model_dir + "failed-print-manifest.json"] = json.dumps({
            "schema": 1, "model_id": "failed-print",
            "runtime_io": {"input_blob": "in0", "output_blob": "out0", "output_type": "failure_probability"},
            "assets": {name: {"bytes": len(data), "sha256": checksums[name]} for name, data in failed.items()},
        }).encode()
        for notice in ("LICENSE.md", "THIRD_PARTY_NOTICES.md", "AGPL-3.0.txt", "APACHE-2.0.txt"):
            files["usr/share/licenses/k2-print-watch-model-failed-print/" + notice] = b"fixture"
        repository = apk_feed.FEED_URL + "/v1/armv7/Packages.adb"
        files.update({
            "etc/apk/k2-unlocked.repositories": (repository + "\n").encode(),
            "etc/apk/keys/k2-unlocked.rsa.pub": apk_feed.PUBLIC_KEY.read_bytes(),
            "lib/apk/db/installed": "".join(f"P:{name}\nV:1.0.0-r0\n\n" for name in sorted(packages)).encode(),
            "etc/apk/world": ("\n".join(sorted(packages)) + "\n").encode(),
        })

        def install(platform, feed, destination, scratch):
            archive(destination, files)
            return ({"packages": {name: {"version": "1.0.0-r0"} for name in packages}},
                    repository, {"release_tag": "platform-1.0.0-feed-1", "sha256": artifact_digest(bundle)})

        rootfs = self.root / "apk-rootfs.tar"
        with patch.object(apk_feed, "install", side_effect=install):
            assemble(manifest, self.root, rootfs)
        receipt = validate_trial_rootfs.validate(rootfs)
        self.assertEqual(receipt["model_sha256"], {model_dir + name: value for name, value in checksums.items()})
        with tarfile.open(rootfs) as stable:
            stable_state = json.load(stable.extractfile('etc/k2-unlocked/apk-feed.json'))
        self.assertEqual(stable_state['channel'], 'stable')
        self.assertEqual(stable_state['repository_scope'], 'major')
        self.assertEqual(stable_state['repository'], repository)
        scoped_repository = apk_feed.repository_url('beta', '1', platform_version='1.0.0')
        def scoped_install(platform, feed, destination, scratch):
            archive(destination, {**files, 'etc/apk/k2-unlocked.repositories': (scoped_repository + '\n').encode()})
            return ({'packages': {name: {'version': '1.0.0-r0'} for name in packages},
                     'candidate_channel': 'beta', 'repository_scope': 'platform'},
                    scoped_repository, {'release_tag': 'platform-1.0.0-feed-1', 'sha256': artifact_digest(bundle)})
        scoped_rootfs = self.root / 'scoped-apk-rootfs.tar'
        with patch.object(apk_feed, 'install', side_effect=scoped_install):
            assemble(manifest, self.root, scoped_rootfs)
        validate_trial_rootfs.validate(scoped_rootfs)
        with tarfile.open(scoped_rootfs) as scoped:
            state = json.load(scoped.extractfile('etc/k2-unlocked/apk-feed.json'))
        self.assertEqual(state['repository_scope'], 'platform')
        self.assertEqual(state['repository'], scoped_repository)
        layout_path = "etc/k2-unlocked/data-layout-assembled.json"
        original_layout = files[layout_path]
        for key, value in (("path", ".k2-unlocked/printer_data/backups"),
                           ("user", "moonraker"), ("group", "root"), ("mode", "0770")):
            with self.subTest(backup_field=key):
                layout = json.loads(original_layout)
                backup = next(d for d in layout["directories"] if d["path"].endswith("/backups"))
                backup[key] = value
                files[layout_path] = json.dumps(layout).encode()
                damaged = self.root / f"invalid-backup-{key}.tar"
                with patch.object(apk_feed, "install", side_effect=install):
                    assemble(manifest, self.root, damaged)
                with self.assertRaisesRegex(ValueError, "config/backups"):
                    validate_trial_rootfs.validate(damaged)
        files[layout_path] = original_layout
        failed_manifest = model_dir + "failed-print-manifest.json"
        original_manifest = files[failed_manifest]
        files[failed_manifest] = original_manifest.replace(b"failure_probability", b"logit")
        invalid_contract = self.root / "invalid-contract.tar"
        with patch.object(apk_feed, "install", side_effect=install):
            assemble(manifest, self.root, invalid_contract)
        with self.assertRaisesRegex(ValueError, "Invalid failed-print inference contract"):
            validate_trial_rootfs.validate(invalid_contract)
        files[failed_manifest] = original_manifest
        for index, (key, error) in enumerate([
                (model_dir + "failed-print.bin", "model asset checksum mismatch"),
                (model_dir + "failed-print.param", "Missing or incomplete"),
                ("usr/share/licenses/k2-print-watch-model-failed-print/LICENSE.md", "Missing failed-print notice")]):
            original = files.pop(key)
            if index == 0:
                files[key] = b"x" * len(original)
            damaged = self.root / f"failed-model-{index}.tar"
            with patch.object(apk_feed, "install", side_effect=install):
                assemble(manifest, self.root, damaged)
            with self.assertRaisesRegex(ValueError, error):
                validate_trial_rootfs.validate(damaged)
            files[key] = original
        files[model_dir + "bed-debris.bin"] = b"modified weights"
        broken = self.root / "corrupted-model.tar"
        with patch.object(apk_feed, "install", side_effect=install):
            assemble(manifest, self.root, broken)
        with self.assertRaisesRegex(ValueError, "model asset checksum mismatch"):
            validate_trial_rootfs.validate(broken)
        with tarfile.open(rootfs) as staged:
            self.assertEqual(staged.extractfile("etc/k2-unlocked/data-layout.json").read(),
                             b"original package data-layout file")
            self.assertEqual(staged.extractfile("etc/conf.d/k2-data-layout").read(),
                             b"layout_manifest=/etc/k2-unlocked/data-layout-assembled.json\n")
            self.assertIn("etc/init.d/k2-creality-bridge", staged.getnames())
            mappings = json.load(staged.extractfile("etc/k2-unlocked/defaults/settings.json"))
            self.assertIn({"source": "timelapse/timelapse.cfg",
                           "target": "k2-unlocked-services/timelapse.cfg"}, mappings)
            self.assertEqual(staged.getmember("etc/runlevels/default/k2-timelapse").linkname,
                             "/etc/init.d/k2-timelapse")
            self.assertEqual(staged.getmember("etc/runlevels/default/k2-print-watch").linkname,
                             "/etc/init.d/k2-print-watch")
            self.assertEqual(staged.getmember("etc/runlevels/default/k2-creality-bridge").linkname,
                             "/etc/init.d/k2-creality-bridge")
            self.assertNotIn("etc/runlevels/boot/k2-creality-bridge", staged.getnames())
            system = staged.extractfile("etc/conf.d/k2-system").read()
            self.assertIn(b"service_socket_gid=", system)
            self.assertIn(b"approved_services=k2-klipper,k2-creality-bridge,dropbear\n", system)
            self.assertIn(b"moonraker_services=k2-camera,k2-creality-bridge,k2-hardware-bus,k2-klipper,k2-moonraker,k2-print-watch\n", system)
            for setting in (
                b"apk_stable_base_url=https://k2unlocked.org/apk",
                b"apk_alpha_base_url=https://dev.k2unlocked.org/alpha",
                b"apk_beta_base_url=https://dev.k2unlocked.org/beta",
                b"firmware_stable_url=https://k2unlocked.org/firmware/latest.json",
                b"firmware_alpha_url=https://dev.k2unlocked.org/firmware/alpha/latest.json",
                b"firmware_beta_url=https://dev.k2unlocked.org/firmware/beta/latest.json",
            ):
                self.assertEqual(system.splitlines().count(setting), 1)
            self.assertEqual(staged.extractfile("etc/nginx/http.d/k2-unlocked.conf").read(),
                             b"# package-owned nginx config")

        # Modern signed feed includes a native binary and noarch OpenRC
        # service package together; OpenRC pulls it through Klipper's need.
        files[model_dir + "bed-debris.bin"] = model_files["bed-debris.bin"]
        packages.update(apk_feed.HARDWARE_BUS_PACKAGES)
        files["lib/apk/db/installed"] = "".join(
            f"P:{name}\nV:1.0.0-r0\n\n" for name in sorted(packages)).encode()
        files["etc/apk/world"] = ("\n".join(sorted(packages)) + "\n").encode()
        bus = {
            "usr/sbin/k2-hardware-bus": ARM_ELF,
            "etc/init.d/k2-hardware-bus": SERVICE,
            "etc/k2-unlocked/hardware-bus/recovery-v1.conf": b"schema=1\n",
            "etc/k2-unlocked/hardware-bus/readiness-v1.conf": b"version=1\n",
            "usr/share/licenses/k2-unlocked-hardware-bus/LICENSE": b"GPL-3.0\n",
        }
        for module in ("k2_hardware_bus_client.py", "k2_hardware_bus_cfs.py",
                       "k2_hardware_bus_codec.py", "k2_hardware_bus_context.py"):
            bus["usr/lib/k2-unlocked/klipper/klippy/extras/" + module] = b"# fixture\n"
        modes = {path: 0o644 for path in bus if path.endswith((".conf", ".py", "LICENSE"))}
        files.update(bus)
        files["etc/init.d/k2-klipper"] = SERVICE + b"depend() {\n    need k2-application-settings k2-hardware-bus\n}\n"
        layout = json.loads(original_layout)
        layout["directories"].append({"path": ".k2-unlocked/printer_data/logs/hardware-bus",
                                      "user": "klipper", "group": "klipper", "mode": "0750"})
        files[layout_path] = json.dumps(layout).encode()
        def bus_install(platform, feed, destination, scratch):
            archive(destination, files, modes)
            return ({"packages": {name: {"version": "1.0.0-r0"} for name in packages}},
                    repository, {"release_tag": "platform-1.0.0-feed-1", "sha256": artifact_digest(bundle)})
        native_rootfs = self.root / "native-bus-rootfs.tar"
        with patch.object(apk_feed, "install", side_effect=bus_install):
            assemble(manifest, self.root, native_rootfs)
        validate_trial_rootfs.validate(native_rootfs)
        with tarfile.open(native_rootfs) as staged:
            self.assertIn("etc/init.d/k2-hardware-bus", staged.getnames())
            self.assertNotIn("etc/runlevels/default/k2-hardware-bus", staged.getnames())
            self.assertEqual(staged.extractfile("usr/sbin/k2-hardware-bus").read(), ARM_ELF)
        # Incomplete files/dependency/layout cannot pass staged-root validation.
        for i, (path, bad, message) in enumerate((
                ("usr/sbin/k2-hardware-bus", b"not an ELF", "Expected ARM ELF32 for Hardware Bus"),
                ("etc/init.d/k2-klipper", SERVICE, "Klipper must require"),
                (layout_path, original_layout, "Invalid Hardware Bus log directory ownership"),
                ("etc/k2-unlocked/hardware-bus/recovery-v1.conf", b"", "Missing or invalid Hardware Bus package file"),
                ("etc/k2-unlocked/hardware-bus/readiness-v1.conf", b"", "Missing or invalid Hardware Bus package file"),
        )):
            original = files[path]
            files[path] = bad
            damaged = self.root / f"invalid-native-bus-{i}.tar"
            with patch.object(apk_feed, "install", side_effect=bus_install):
                assemble(manifest, self.root, damaged)
            with self.assertRaisesRegex(ValueError, message):
                validate_trial_rootfs.validate(damaged)
            files[path] = original

    def test_ssh_startup_report_does_not_enable_the_general_report(self):
        _, rootfs = self.stage("--ssh-startup-report")
        with tarfile.open(rootfs) as staged:
            self.assertEqual(staged.extractfile("etc/conf.d/k2-ssh-prepare").read(),
                             b"ssh_report=true\n")
            self.assertNotIn("etc/runlevels/boot/k2-trial-report", staged.getnames())

    def test_validation_rejects_replaced_tar(self):
        _, rootfs = self.stage()
        replacement = self.root / "replacement"
        replacement.write_bytes(b"replacement")
        check = validate_trial_rootfs.validate_settings

        def replace_after_read(tar, members):
            check(tar, members)
            replacement.replace(rootfs)

        with patch.object(validate_trial_rootfs, "validate_settings", replace_after_read):
            with self.assertRaisesRegex(ValueError, "changed during validation"):
                validate_trial_rootfs.validate(rootfs)

    def test_partial_receipt_write_can_be_retried(self):
        receipt = self.root / "receipt.json"

        def fail_write(_, stream, **kwargs):
            stream.write("{")
            raise OSError("fixture write failed")

        with patch.object(validate_trial_rootfs.json, "dump", fail_write):
            with self.assertRaisesRegex(OSError, "fixture write failed"):
                validate_trial_rootfs.publish_receipt({"schema": 1}, receipt)
        self.assertFalse(receipt.exists())
        validate_trial_rootfs.publish_receipt({"schema": 1}, receipt)
        self.assertEqual(json.loads(receipt.read_text()), {"schema": 1})
        with self.assertRaises(FileExistsError):
            validate_trial_rootfs.publish_receipt({"schema": 2}, receipt)
        self.assertEqual(json.loads(receipt.read_text()), {"schema": 1})
