import gzip
import io
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile


COLLECTOR = runpy.run_path(str(Path(__file__).resolve().parents[1] / "runtime/k2-logs"))


class Pipe(io.BytesIO):
    def tell(self):
        raise io.UnsupportedOperation("SSH stdout is a pipe")


class LogCollectorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def test_streams_original_logs_and_reports(self):
        data = COLLECTOR["DATA"]
        camera = b"Dec 21 10:07:03 fixture-host user.notice k2-camera: USB camera stopped\n"
        bridge = b"Dec 21 10:07:04 fixture-host user.notice k2-creality-bridge[7]: upload failed\n"
        watch = b"Dec 21 10:07:05 fixture-host user.notice k2-print-watch: inference stopped\n"
        nginx = b"Dec 21 10:07:06 fixture-host daemon.warn fixture-host k2_nginx: upstream timed out\n"
        ssh = b"Dec 21 10:07:07 fixture-host authpriv.notice dropbear[7]: session closed\n"
        messages = camera + bridge + watch + nginx + ssh
        access = b'[21/Dec/2026:10:07:03 +0000] "POST /upload HTTP/1.1" 502 44 "-" "-"\n'
        klipper = b"===== Config file =====\n[printer]\nkinematics: corexy\n=======================\nMCU shutdown\n"
        moonraker = b"#################### Moonraker Configuration ####################\n[server]\nport: 7125\n"
        update = b'{"schema": 1, "failure_stage": "write-rootfs"}\n'
        self.write("var/log/messages", messages)
        self.write("var/log/nginx-access.log.0", access)
        self.write("mnt/UDISK/K2-upgrade.log", b"Upgrade complete\n")
        self.write(f"{data}/system/platform/private/ssh-startup.txt", b"SSH credentials prepared\n")
        self.write("var/log/k2-unlocked/touchscreen/touchscreen.log", b"Previous touchscreen output\n")
        self.write("var/log/k2-unlocked/creality-bridge/creality-bridge.log", b"Previous bridge output\n")
        self.write(f"{data}/printer_data/logs/klipper/klippy.log.1.gz", gzip.compress(klipper))
        self.write(f"{data}/printer_data/logs/moonraker/moonraker.log", moonraker)
        self.write("sys/fs/pstore/dmesg-ramoops-0", b"Previous kernel panic\n")
        report = self.root / data / "update/reports/fixture-attempt/update-report.zip"
        report.parent.mkdir(parents=True)
        with zipfile.ZipFile(report, "w") as source:
            source.writestr("summary.json", update)
            source.writestr("unrelated.txt", "unrelated")
        config = self.write(f"{data}/printer_data/config/printer.cfg", b"Standalone configuration")
        (self.root / "var/log/rc.log").symlink_to(config)

        pipe = Pipe()
        command = subprocess.CompletedProcess(("dmesg",), 0, stdout=b"Live kernel log\n")
        with patch("subprocess.run", return_value=command), zipfile.ZipFile(pipe, "w") as archive:
            skipped = COLLECTOR["collect"](archive, self.root)
        self.assertEqual(skipped, ["Print Watch captures: configuration unavailable"])
        with zipfile.ZipFile(io.BytesIO(pipe.getvalue())) as archive:
            self.assertIsNone(archive.testzip())
            self.assertNotIn("boot/rc.log", archive.namelist())
            self.assertNotIn("config/printer.cfg", archive.namelist())
            self.assertEqual(archive.read("system/messages"), messages)
            self.assertEqual(archive.read("services/k2-camera.log"), camera)
            self.assertEqual(archive.read("services/k2-creality-bridge.log"), bridge)
            self.assertEqual(archive.read("services/k2-print-watch.log"), watch)
            self.assertEqual(archive.read("services/k2_nginx.log"), nginx)
            self.assertEqual(archive.read("services/dropbear.log"), ssh)
            self.assertEqual(archive.read("update/K2-upgrade.log"), b"Upgrade complete\n")
            self.assertEqual(archive.read("boot/ssh-startup.txt"), b"SSH credentials prepared\n")
            self.assertIn("legacy/touchscreen/touchscreen.log", archive.namelist())
            self.assertIn("legacy/creality-bridge/creality-bridge.log", archive.namelist())
            self.assertEqual(archive.read("web/nginx-access.log.0"), access)
            self.assertEqual(archive.read("klipper/klippy.log.1.decompressed"), klipper)
            self.assertEqual(archive.read("moonraker/moonraker.log"), moonraker)
            self.assertEqual(archive.read("boot/pstore/dmesg-ramoops-0"), b"Previous kernel panic\n")
            self.assertEqual(archive.read("boot/kernel.log"), b"Live kernel log\n")
            self.assertEqual(archive.read("update/report-1.json"), update)

    def test_downloaded_updater_reports_are_exported_verbatim(self):
        bundle = io.BytesIO()
        with zipfile.ZipFile(bundle, "w") as report:
            report.writestr("report.txt", b"LCD check failed")
            report.writestr("report.json", b'{"status":"blocked"}')
        files = {"K2-update-report.txt": b"LCD check failed", "K2-update-report.json": b'{"status":"blocked"}',
                 "K2-update-report.zip": bundle.getvalue(), "K2-upgrade.log": b"Stopped"}
        for name, content in files.items():
            self.write(f"mnt/UDISK/{name}", content)
        self.write("mnt/UDISK/K2-update-report.zip.old", b"unrelated")
        self.write("mnt/UDISK/firmware.zip", b"private")
        for groups in (None, ["update"], ["camera"]):
            out = io.BytesIO()
            with patch("subprocess.run", side_effect=OSError), zipfile.ZipFile(out, "w") as archive:
                COLLECTOR["collect"](archive, self.root, groups)
            with zipfile.ZipFile(out) as archive:
                self.assertIsNone(archive.testzip())
                found = {name: archive.read(name) for name in archive.namelist() if name.startswith("update/")}
                expected = {} if groups == ["camera"] else {"update/" + k: v for k, v in files.items()}
                self.assertEqual(found, expected)

    def test_missing_and_symlinked_updater_reports_are_skipped(self):
        private = self.write("mnt/UDISK/private", b"private")
        (private.parent / "K2-update-report.txt").symlink_to(private)
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            COLLECTOR["collect"](archive, self.root, ["update"])
            self.assertEqual(archive.namelist(), [])

    def test_excludes_retired_jpeg_trial_captures(self):
        self.write(str(COLLECTOR["PRINT_WATCH_CONFIG"]),
                   b"[print_watch]\nfailed_print_capture_dir=/mnt/UDISK/prints\ncapture_dir=/mnt/UDISK/rises\n")
        for directory, session in (("prints", "print-123"), ("rises", "rise-123")):
            self.write(f"mnt/UDISK/{directory}/{session}/frame-0001.jpeg", b"retired JPEG input")
            self.write(f"mnt/UDISK/{directory}/{session}/summary.json", b'{"alerts":1}')
        archive, notes = self.capture_archive(["print-watch"])
        self.assertEqual(archive.namelist(), [])

    def capture_archive(self, groups=None):
        output = Pipe()
        with patch("subprocess.run", side_effect=FileNotFoundError), zipfile.ZipFile(output, "w") as archive:
            notes = COLLECTOR["collect"](archive, self.root, groups)
        archive = zipfile.ZipFile(io.BytesIO(output.getvalue()))
        self.addCleanup(archive.close)
        self.assertIsNone(archive.testzip())
        return archive, notes

    def test_collects_threshold_inputs_from_the_default_with_old_or_missing_config(self):
        data = COLLECTOR["DATA"]
        config = str(COLLECTOR["PRINT_WATCH_CONFIG"])
        directory = f"{data}/scratch/print-watch/failed-print-threshold"
        session = f"{directory}/failed-print-threshold-ABCD2345"
        raw = b"synthetic NV12 input"
        self.write(f"{session}/frame-0001.nv12", raw)
        self.write(f"{session}/frames.jsonl", b'{"score":0.8,"image_file":"frame-0001.nv12"}\n')
        self.write(f"{session}/summary.json", b'{"status":{"alerts":0}}')
        self.write(f"{session}/frame-0002.jpeg", b"excluded JPEG input")
        for saved in (None, b"[print_watch]\n", b"[print_watch]\nfailed_print_threshold_capture_dir=\n"):
            with self.subTest(config=saved):
                if saved is not None:
                    self.write(config, saved)
                archive, notes = self.capture_archive(["print-watch"])
                self.assertEqual(archive.read("print-watch/failed-print-threshold/frame-0001.nv12"), raw)
                self.assertIn("print-watch/failed-print-threshold/frames.jsonl", archive.namelist())
                self.assertIn("print-watch/failed-print-threshold/summary.json", archive.namelist())
                self.assertFalse(any(name.endswith(".jpeg") for name in archive.namelist()))
                self.assertIn("Print Watch failed-print-threshold capture: latest saved capture", notes)

    def test_latest_threshold_crossing_wins_over_an_older_confirmed_detection(self):
        data = COLLECTOR["DATA"]
        custom = f"{data}/scratch/print-watch/trial"
        default = f"{data}/scratch/print-watch/failed-print-threshold"
        self.write(str(COLLECTOR["PRINT_WATCH_CONFIG"]),
                   ('{"failed_print_threshold_capture_dir":"/' + custom + '"}').encode())
        for directory, name, alerts, stamp in ((custom, "ALPHA", 1, 10), (default, "BRAVO", 0, 20)):
            session = f"{directory}/failed-print-threshold-{name}"
            summary = self.write(f"{session}/summary.json", ('{"status":{"alerts":' + str(alerts) + '}}').encode())
            self.write(f"{session}/frame-0001.nv12", name.encode())
            os.utime(summary.parent, (stamp, stamp))
        archive, notes = self.capture_archive(["print-watch"])
        self.assertEqual(archive.read("print-watch/failed-print-threshold/frame-0001.nv12"), b"BRAVO")
        self.assertEqual(len(archive.namelist()), len(set(archive.namelist())))

    def test_collects_exact_bed_alert_frames_and_summary(self):
        self.write(str(COLLECTOR["PRINT_WATCH_CONFIG"]),
                   b"[print_watch]\nbed_debris_alert_capture_dir=/mnt/UDISK/bed-alerts\n")
        directory = "mnt/UDISK/bed-alerts"
        session = f"{directory}/bed-debris-alert-12345"
        self.write(f"{session}/summary.json", b'{"metrics":{"alerts":1}}')
        for number in (7, 8):
            self.write(f"{session}/frame-{number:04d}.nv12", bytes([number]) * 345600)
        self.write(f"{session}/private.cfg", b"not diagnostic input")
        self.write(f"{session}/unrelated.nv12", b"not diagnostic input")
        (self.root / session / "frame-0009.nv12").symlink_to("private.cfg")
        archive, notes = self.capture_archive()
        members = [name for name in archive.namelist() if name.startswith("print-watch/")]
        self.assertEqual(sorted(members), ["print-watch/bed-debris-alert/frame-0007.nv12",
                                         "print-watch/bed-debris-alert/frame-0008.nv12",
                                         "print-watch/bed-debris-alert/summary.json"])
        self.assertEqual(archive.read(members[0]), bytes([7]) * 345600)

    def test_does_not_follow_capture_directory_symlinks(self):
        self.write(str(COLLECTOR["PRINT_WATCH_CONFIG"]),
                   b"[print_watch]\nbed_debris_alert_capture_dir=/mnt/UDISK/redirect\n")
        secret = self.write("private/bed-debris-alert-123/frame-0001.nv12", b"unrelated private input")
        redirect = self.root / "mnt/UDISK/redirect"
        redirect.symlink_to(secret.parent.parent, target_is_directory=True)
        archive, notes = self.capture_archive(["print-watch"])
        self.assertEqual(archive.namelist(), [])
        self.assertTrue(any("unavailable" in note for note in notes))

    def test_hardware_bus_current_and_dated_logs_only(self):
        directory = f"{COLLECTOR['PRINTER_LOGS']}/hardware-bus"
        expected = {
            "k2-hardware-bus.log": b"current summary\n",
            "k2-hardware-bus.log.2027-01-01": b"dated summary\n",
            "k2-hardware-bus.log.2026-12-31": b"older summary\n",
        }
        for name, content in expected.items():
            self.write(f"{directory}/{name}", content)
        self.write(f"{directory}/k2-hardware-bus.log.2026-12-30.gz",
                   gzip.compress(b"compressed dated summary\n"))
        private = self.write(f"{directory}/k2-hardware-bus.log.private", b"private")
        for name in ("k2-hardware-bus.log.1", "k2-hardware-bus.trace",
                     "k2-hardware-bus.log.raw", "k2-hardware-bus.log.lock",
                     "k2-hardware-bus.log.2026-12-28.tmp", "k2-hardware-bus.lease"):
            self.write(f"{directory}/{name}", b"not a known summary rotation")
        self.write(f"{COLLECTOR['PRINTER_LOGS']}/klipper/klippy.log", b"Klipper log\n")
        self.write(f"{directory}/klippy.log", b"not a known Hardware Bus log")
        self.write(f"{COLLECTOR['DATA']}/printer_data/k2-hardware-bus.log", b"wrong lab path")
        self.write(f"{COLLECTOR['DATA']}/printer_data/config/recovery.conf", b"private config")
        (private.parent / "k2-hardware-bus.log.2026-12-29").symlink_to(private)
        (private.parent / "k2-hardware-bus.log.2026-12-27").mkdir()
        os.mkfifo(private.parent / "k2-hardware-bus.log.2026-12-26")
        for groups in (None, ["hardware-bus"], ["klipper"], ["camera"]):
            with self.subTest(groups=groups):
                archive, notes = self.capture_archive(groups)
                found = {name: archive.read(name) for name in archive.namelist()
                         if name.startswith("hardware-bus/")}
                wanted = {} if groups in (["klipper"], ["camera"]) else {
                    f"hardware-bus/{name}": content for name, content in expected.items()}
                self.assertEqual(found, wanted)
                self.assertFalse(any("private" in name or "recovery.conf" in name
                                     for name in archive.namelist()))
                if groups == ["hardware-bus"]:
                    self.assertEqual(set(archive.namelist()), set(wanted))
                    self.assertEqual(notes, [])

    def test_hardware_bus_previous_directory_preserved_without_collision(self):
        old = f"{COLLECTOR['PRINTER_LOGS']}/klipper"
        new = f"{COLLECTOR['PRINTER_LOGS']}/hardware-bus"
        sources = {}
        for directory, label in [(old, b"previous"), (new, b"current")]:
            for suffix in ("", ".2027-01-01"):
                sources[(directory, suffix)] = self.write(
                    f"{directory}/k2-hardware-bus.log{suffix}", label + suffix.encode())
        self.write(f"{old}/k2-hardware-bus.log.2026-12-31.gz", gzip.compress(b"excluded"))
        self.write(f"{old}/k2-hardware-bus.log.raw", b"excluded")
        private = self.write("private/credential", b"private")
        os.link(private, sources[(old, "")].with_name("k2-hardware-bus.log.2026-12-30"))
        archive, notes = self.capture_archive(["hardware-bus"])
        expected = {
            "hardware-bus/k2-hardware-bus.log": b"current",
            "hardware-bus/k2-hardware-bus.log.2027-01-01": b"current.2027-01-01",
            "hardware-bus/legacy-klipper/k2-hardware-bus.log": b"previous",
            "hardware-bus/legacy-klipper/k2-hardware-bus.log.2027-01-01": b"previous.2027-01-01",
        }
        self.assertEqual({name: archive.read(name) for name in archive.namelist()}, expected)
        self.assertIn("hardware-bus/legacy-klipper/k2-hardware-bus.log.2026-12-30 unavailable or incomplete", notes)
        for (directory, suffix), path in sources.items():
            self.assertEqual(path.read_bytes(), (b"previous" if directory == old else b"current") + suffix.encode())
        archive, _ = self.capture_archive(["klipper"])
        self.assertFalse(any("k2-hardware-bus" in name for name in archive.namelist()))
        # A printer upgraded from the previous directory can report history
        # before the new service has ever created its current log.
        for (directory, _), path in sources.items():
            if directory == new:
                path.unlink()
        archive, _ = self.capture_archive(["hardware-bus"])
        self.assertEqual({name: archive.read(name) for name in archive.namelist()},
                         {name: value for name, value in expected.items() if "legacy-klipper/" in name})

    def test_cli_support_zip_includes_new_and_previous_logs(self):
        log_root = COLLECTOR["PRINTER_LOGS"]
        self.write(f"{log_root}/hardware-bus/k2-hardware-bus.log", b"new log")
        self.write(f"{log_root}/klipper/k2-hardware-bus.log", b"old log")
        # Invoke the real CLI entrypoint and streaming stdout, substituting
        # only the disposable printer filesystem and external commands.
        original = COLLECTOR["collect"]
        for args in ([], ["hardware-bus"]):
            pipe = Pipe()
            class Stdout:
                buffer = pipe
                def isatty(self): return False
            out = Stdout()
            cmd = subprocess.CompletedProcess(("dmesg",), 0, stdout=b"")
            with patch.dict(COLLECTOR["main"].__globals__,
                            {"collect": lambda archive, _root, groups: original(archive, self.root, groups)}), \
                 patch("sys.argv", ["k2-logs", *args]), patch("sys.stdout", out), \
                 patch("subprocess.run", return_value=cmd):
                self.assertEqual(COLLECTOR["main"](), 0)
            with zipfile.ZipFile(io.BytesIO(pipe.getvalue())) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(archive.read("hardware-bus/k2-hardware-bus.log"), b"new log")
                self.assertEqual(archive.read("hardware-bus/legacy-klipper/k2-hardware-bus.log"), b"old log")
                self.assertIn(("Groups: hardware-bus" if args else "Groups: all").encode(),
                              archive.read("summary.txt"))

    def test_hardware_bus_export_rejects_hardlinked_private_file(self):
        directory = f"{COLLECTOR['PRINTER_LOGS']}/hardware-bus"
        private = self.write("private/credential", b"private")
        current = self.write(f"{directory}/k2-hardware-bus.log", b"real summary")
        os.link(private, current.with_name(current.name + ".2027-01-01"))
        archive, notes = self.capture_archive(["hardware-bus"])
        self.assertEqual(archive.namelist(), ["hardware-bus/k2-hardware-bus.log"])
        self.assertEqual(archive.read(archive.namelist()[0]), b"real summary")
        self.assertIn("hardware-bus/k2-hardware-bus.log.2027-01-01 unavailable or incomplete", notes)

    def test_hardware_bus_absent_without_daemon(self):
        archive, notes = self.capture_archive(["hardware-bus"])
        self.assertEqual(archive.namelist(), [])
        self.assertEqual(notes, [])

    def test_hardware_bus_export_does_not_follow_directory_symlink(self):
        private = self.write("private/k2-hardware-bus.log", b"private")
        directory = self.root / COLLECTOR["PRINTER_LOGS"] / "hardware-bus"
        directory.parent.mkdir(parents=True)
        directory.symlink_to(private.parent, target_is_directory=True)
        archive, notes = self.capture_archive(["hardware-bus"])
        self.assertEqual(archive.namelist(), [])
        self.assertIn("hardware-bus/k2-hardware-bus.log unavailable or incomplete", notes)

    def test_hardware_bus_live_rotation_missing_source_reported(self):
        directory = f"{COLLECTOR['PRINTER_LOGS']}/hardware-bus"
        current = self.write(f"{directory}/k2-hardware-bus.log", b"old current")
        self.write(f"{directory}/k2-hardware-bus.log.2026-12-31", b"older rotation")
        original = COLLECTOR["write_log"]
        def rotate_before_open(archive, root, relative, member):
            if relative.name == current.name:
                current.rename(current.with_name(current.name + ".2027-01-01"))
            return original(archive, root, relative, member)
        with patch.dict(COLLECTOR["collect"].__globals__,
                        {"write_log": rotate_before_open}):
            archive, notes = self.capture_archive(["hardware-bus"])
        self.assertIn("hardware-bus/k2-hardware-bus.log unavailable or incomplete", notes)
        self.assertEqual(archive.read("hardware-bus/k2-hardware-bus.log.2026-12-31"),
                         b"older rotation")

    def test_hardware_bus_live_truncation_reported(self):
        directory = f"{COLLECTOR['PRINTER_LOGS']}/hardware-bus"
        current = self.write(f"{directory}/k2-hardware-bus.log", b"original summary")
        original = COLLECTOR["copy_snapshot"]
        def truncate_after_snapshot_size(source, output, remaining):
            os.truncate(current, 3)
            return original(source, output, remaining)
        with patch.dict(COLLECTOR["collect"].__globals__,
                        {"copy_snapshot": truncate_after_snapshot_size}):
            archive, notes = self.capture_archive(["hardware-bus"])
        self.assertIn("hardware-bus/k2-hardware-bus.log unavailable or incomplete", notes)
        self.assertEqual(archive.read("hardware-bus/k2-hardware-bus.log"), b"ori")

    def test_other_log_groups_do_not_collect_print_watch_images(self):
        data = COLLECTOR["DATA"]
        self.write(f"{data}/scratch/print-watch/failed-print-threshold/failed-print-threshold-ABCD/frame-0001.nv12", b"input")
        archive, notes = self.capture_archive(["camera"])
        self.assertEqual(archive.namelist(), [])
        self.assertFalse(any("Print Watch" in note for note in notes))

    def test_collects_selected_application_and_boot_groups(self):
        data = COLLECTOR["DATA"]
        camera = b"Dec 21 10:07:03 fixture-host user.notice k2-camera: test frame\n"
        watch = b"Dec 21 10:07:05 fixture-host user.notice k2-print-watch: inference stopped\n"
        self.write("var/log/messages", camera + watch)
        self.write("var/log/rc.log", b"Boot output\n")
        self.write("var/log/k2-unlocked/klippy.log", b"Legacy Klipper output\n")
        self.write("var/log/k2-unlocked/moonraker.log", b"Legacy Moonraker output\n")
        self.write(f"{data}/printer_data/logs/klipper/klippy.log", b"Klipper output\n")
        self.write(f"{data}/printer_data/logs/moonraker/moonraker.log", b"Moonraker output\n")
        self.write("mnt/UDISK/K2-upgrade.log", b"Upgrade output\n")
        output = io.BytesIO()
        command = subprocess.CompletedProcess(("dmesg",), 0, stdout=b"Live output\n")
        with patch("subprocess.run", return_value=command) as commands, zipfile.ZipFile(output, "w") as archive:
            skipped = COLLECTOR["collect"](archive, self.root, ["camera", "klipper", "boot", "camera"])
        self.assertEqual(skipped, [])
        self.assertEqual([call.args[0][0] for call in commands.call_args_list], ["dmesg", "rc-status", "logread"])
        with zipfile.ZipFile(output) as archive:
            self.assertEqual(set(archive.namelist()), {
                "services/k2-camera.log", "legacy/system/klippy.log", "klipper/klippy.log",
                "boot/rc.log", "boot/kernel.log", "boot/openrc-status.log",
            })
            self.assertEqual(archive.namelist().count("services/k2-camera.log"), 1)
            self.assertEqual(archive.read("services/k2-camera.log"), camera)

    def test_does_not_follow_a_log_past_its_snapshot(self):
        captured = b"Captured before collection\n"
        source = io.BytesIO(captured + b"Appended after collection started\n")
        output = io.BytesIO()
        COLLECTOR["copy_snapshot"](source, output, len(captured))
        self.assertEqual(output.getvalue(), captured)

    def test_missing_commands_and_truncated_gzip_leave_a_readable_zip(self):
        self.write("var/log/messages.1.gz", gzip.compress(b"Diagnostic message\n")[:-5])
        output = io.BytesIO()
        with patch("subprocess.run", side_effect=FileNotFoundError), zipfile.ZipFile(output, "w") as archive:
            skipped = COLLECTOR["collect"](archive, self.root)
        self.assertIn("system/messages.1.decompressed unavailable or incomplete", skipped)
        self.assertIn("boot/kernel.log unavailable", skipped)
        with zipfile.ZipFile(output) as archive:
            self.assertIsNone(archive.testzip())
