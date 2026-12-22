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

    def test_collects_the_latest_saved_failure_images_and_trace(self):
        self.write(str(COLLECTOR["PRINT_WATCH_CONFIG"]),
                   b"[print_watch]\nfailed_print_capture_dir=/mnt/UDISK/captures\ncapture_dir=\n")
        capture = "mnt/UDISK/captures"
        for session, alerts, timestamp in (("print-1", 1, 10), ("print-2", 2, 20), ("print-3", 0, 30)):
            summary = self.write(f"{capture}/{session}/summary.json", f'{{"alerts":{alerts}}}'.encode())
            self.write(f"{capture}/{session}/frame-0001.jpeg", session.encode())
            self.write(f"{capture}/{session}/frames.jsonl", b'{"frame":1}\n')
            self.write(f"{capture}/{session}/unrelated.jpeg", b"not a Print Watch frame")
            os.utime(summary.parent, (timestamp, timestamp))
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            notes = []
            COLLECTOR["write_captures"](archive, self.root, notes)
        self.assertIn("Print Watch failed-print capture: latest saved detection", notes)
        with zipfile.ZipFile(output) as archive:
            self.assertEqual(sorted(archive.namelist()), [
                "print-watch/failed-print/frame-0001.jpeg", "print-watch/failed-print/frames.jsonl",
                "print-watch/failed-print/summary.json",
            ])
            self.assertEqual(archive.read("print-watch/failed-print/frame-0001.jpeg"), b"print-2")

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
