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
from stage_trial_rootfs import APP_SERVICES, STARTUP
import validate_trial_rootfs
from verify_trial_inputs import REPOSITORIES, artifact_digest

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


def archive(output, files):
    with tarfile.open(output, "w") as tar:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            if isinstance(data, str):
                entry.type = tarfile.SYMTYPE
                entry.linkname = data
                tar.addfile(entry)
                continue
            entry.size = len(data)
            entry.mode = 0o755
            tar.addfile(entry, io.BytesIO(data))


def platform_files():
    accounts = ("root", "klipper", "moonraker", "touchscreen", "camera", "nginx", "k2-config")
    ids = "".join(f"{name}:x:{uid}:\n" for uid, name in enumerate(accounts)).encode()
    return {
        "etc/passwd": ids, "etc/group": ids, "etc/rc.conf": b"# fixture\n",
        "etc/k2-unlocked/default-root.sha512": b"fixture\n",
        "etc/init.d/nginx": SERVICE + b"start_pre() {\n}\n",
        "etc/init.d/dropbear": SERVICE, "etc/init.d/k2-bootsplash": SERVICE,
        "etc/conf.d/dropbear": b'DROPBEAR_OPTS=""\n',
        "etc/runlevels/boot/k2-bootsplash": "/etc/init.d/k2-bootsplash",
        "usr/sbin/k2-bootsplash": ARM_ELF,
    }


def config_files():
    files = {f"services/init.d/{service}": SERVICE for service in APP_SERVICES}
    files.update({name: b"# fixture\n" for name in (
        "printer/klipper/models/k2-plus.cfg", "printer/klipper/models/k2-pro.cfg",
        "printer/klipper/cfs.cfg", "printer/moonraker/moonraker.conf",
        "printer/camera/camera.json", "printer/touchscreen/native-screen.cfg",
        "services/fluidd/config.json", "services/mainsail/config.json",
        "services/nginx/k2-unlocked.conf",
    )})
    return files


def kernel_files(directory):
    modules = directory / "modules.tar"
    archive(modules, {"lib/modules/fixture/demo.ko": b"module"})
    boot = b"ANDROID!".ljust(16 * 1024 * 1024, b"\0")
    manifest = {
        "model": "shared", "module_release": "fixture", "boot_image": "boot.img",
        "files": {"modules.tar": artifact_digest(modules), "boot.img": hashlib.sha256(boot).hexdigest()},
    }
    return {"manifest.json": json.dumps(manifest).encode(), "boot.img": boot, "modules.tar": modules.read_bytes()}


def fixture_manifest(directory):
    services = {f"etc/init.d/{name}": SERVICE for name in STARTUP}
    services["etc/init.d/k2-ssh-prepare"] = SERVICE
    services.update({f"usr/sbin/{name}": ARM_ELF for name in STARTUP})
    manifest_path = "etc/k2-unlocked/data-layout-assembled.json"
    modes = {
        **{f"printer_data/config/printer/{app}": "2770"
           for app in ("klipper", "moonraker", "camera", "touchscreen")},
        "system/platform/private": "0700",
        "printer_data/database": "0700",
        "scratch/nginx": "0700",
    }
    services[manifest_path] = json.dumps({
        "directories": [{"path": ".k2-unlocked/" + path, "mode": mode}
                        for path, mode in modes.items()],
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

    def test_cli_assembles_validates_packs_and_bundles(self):
        inputs, rootfs = self.stage()
        licenses = SCRIPTS.parent / "assets/licenses"
        sources = sorted(path for path in licenses.rglob("*") if path.is_file())
        self.assertTrue(sources)
        with tarfile.open(rootfs) as staged:
            self.assertNotIn("etc/runlevels/boot/k2-trial-report", staged.getnames())
            self.assertNotIn("etc/init.d/k2-trial-report", staged.getnames())
            self.assertNotIn("etc/conf.d/k2-ssh-prepare", staged.getnames())
            self.assertEqual(staged.extractfile("etc/conf.d/dropbear").read(),
                             b'DROPBEAR_OPTS=""\nrc_need=k2-ssh-prepare\n')
            network = staged.extractfile("etc/conf.d/k2-network").read()
            self.assertIn(b"wifi_enabled=true\n", network)
            self.assertNotIn(b"ssh_enabled=true", network)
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
            self.assertIn("assembly_inputs", manifest)
            self.assertEqual(manifest["files"]["rootfs.ext4"], artifact_digest(slot))
            with bundled.open("rootfs.ext4") as image:
                self.assertEqual(hashlib.file_digest(image, "sha256").hexdigest(),
                                 manifest["files"]["rootfs.ext4"])
            self.assertIn("k2-install.py", bundled.namelist())
            self.assertEqual(bundled.read("k2-switch.py"), b"# fixture slot switcher")
            self.assertIn("README.md", bundled.namelist())
            self.assertFalse(any(name.startswith("support/") for name in bundled.namelist()))
            for path in sources:
                self.assertEqual(bundled.read("licenses/" + path.relative_to(licenses).as_posix()), path.read_bytes())

    def test_startup_report_can_be_enabled_for_a_diagnostic_trial(self):
        _, rootfs = self.stage("--startup-report")
        with tarfile.open(rootfs) as staged:
            report = staged.getmember("etc/runlevels/boot/k2-trial-report")
            self.assertTrue(report.issym())
            self.assertEqual(report.linkname, "/etc/init.d/k2-trial-report")
            self.assertTrue(staged.getmember("usr/libexec/k2-unlocked/trial-report").mode & 0o111)
        self.command("validate_trial_rootfs", "--rootfs-tar", rootfs,
                     "--output", self.root / "validated.json")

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
