"""Training exports and printer-side capture, without operating real hardware."""

import copy
from contextlib import redirect_stderr
import http.server
import io
import json
import os
from pathlib import Path
import re
import runpy
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import zipfile

COLLECTOR_PATH = Path(__file__).resolve().parents[1] / "runtime/k2-logs"
COLLECTOR = runpy.run_path(str(COLLECTOR_PATH))
GLOBALS = COLLECTOR["main"].__globals__
JPEG = b"\xff\xd8\xff\xdbfixture-camera-full-frame\xff\xd9"
STAMP = "2026-12-29T00:00:00.123456Z"


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.base = self.root / COLLECTOR["EVIDENCE_ROOT"]
        for category in ("samples", "alerts"):
            (self.base / category).mkdir(parents=True)

    def evidence(self, category, suffix="a", bed=False, mutate=None,
                 extra=None, compressed=False):
        name = ("latest-bed-debris.zip" if bed else
                f"{'sample' if category == 'samples' else 'alert'}-"
                f"1234567890123456789-{suffix * 26}.zip")
        path = self.base / category / name
        count = 1 if category == "samples" else 2 if bed else 3
        frames = [{"file": f"frame-{index + 1:04d}.nv12",
                   "number": index + 1, "score": .58,
                   "requested_at": STAMP, "received_at": STAMP,
                   "layer": 10, "active_elapsed_ms": 5000}
                  for index in range(count)]
        summary = {
            "schema_version": 1,
            "model_type": "bed-debris" if bed else "failed-print",
            "model_sha256": "1" * 64, "run_id": "a" * 26,
            "event": "periodic" if category == "samples" else "confirmed",
            "threshold": .67, "confirmed": category == "alerts",
            "frames": frames,
        }
        if category == "alerts":
            summary["notify_accepted"] = True
        if mutate:
            mutate(summary)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED if compressed
                             else zipfile.ZIP_STORED) as source:
            for index in range(count):
                source.writestr(f"frame-{index + 1:04d}.nv12",
                                bytes([index]) * COLLECTOR["NV12_BYTES"])
            source.writestr("summary.json", json.dumps(summary))
            if extra:
                source.writestr(extra, b"private-data")
            source.comment = b"private ZIP comment"
        return path

    def export(self, training):
        output = io.BytesIO()
        notes = []
        with zipfile.ZipFile(output, "w") as archive:
            COLLECTOR["write_evidence"](archive, self.root, notes, training=training)
        return zipfile.ZipFile(io.BytesIO(output.getvalue())), notes

    def test_training_includes_all_retained_samples_and_alerts(self):
        sample = self.evidence("samples")
        near = self.evidence("samples", "b", mutate=lambda s: s.update(event="unconfirmed"))
        alert = self.evidence("alerts")
        bed = self.evidence("alerts", bed=True)
        archive, notes = self.export(True)
        self.assertEqual(notes, [])
        self.assertEqual(set(archive.namelist()), {
            f"print-watch/evidence/{path.parent.name}/{path.name}"
            for path in (sample, near, alert, bed)})
        self.assertIsNone(archive.testzip())
        for member in archive.namelist():
            with zipfile.ZipFile(io.BytesIO(archive.read(member))) as evidence:
                self.assertIsNone(evidence.testzip())
                self.assertEqual(evidence.comment, b"")
                self.assertEqual(evidence.read("frame-0001.nv12"),
                                 bytes(COLLECTOR["NV12_BYTES"]))
        archive, notes = self.export(False)
        self.assertEqual(notes, [])
        self.assertEqual(len(archive.namelist()), 2)
        self.assertTrue(all("/alerts/" in name for name in archive.namelist()))

    def test_rejects_unapproved_content_symlink_corrupt_and_wrong_schema(self):
        good = self.evidence("samples")
        self.evidence("samples", "b", mutate=lambda s: s.update(private_path="/secret"))
        self.evidence("samples", "c", extra="../private.cfg")
        self.evidence("samples", "d", compressed=True)
        self.evidence("samples", "e", mutate=lambda s: s["frames"][0].update(score=float("nan")))
        self.evidence("samples", "f", mutate=lambda s: s["frames"][0].update(file="frame-9999.nv12"))
        (self.base / "samples" /
         ("sample-1234567890123456789-" + "g" * 26 + ".zip")).symlink_to(good)
        (self.base / "samples" /
         ("sample-1234567890123456789-" + "h" * 26 + ".zip")).write_bytes(b"bad zip")
        (self.base / "samples" / "sample-private.zip").write_bytes(b"not app evidence")
        (self.base / "samples" / ".tmp").write_bytes(b"unfinished")
        archive, notes = self.export(True)
        self.assertEqual(archive.namelist(), [f"print-watch/evidence/samples/{good.name}"])
        self.assertEqual(len(notes), 7)
        self.assertNotIn(b"private-data", archive.read(archive.namelist()[0]))

    def test_category_budget_and_regular_file_requirement(self):
        first = self.evidence("samples")
        self.evidence("samples", "b")
        with patch.dict(GLOBALS, {"EVIDENCE_BUDGET": {
                "alerts": COLLECTOR["EVIDENCE_BUDGET"]["alerts"],
                "samples": first.stat().st_size + 128}}):
            archive, _ = self.export(True)
        self.assertEqual(len(archive.namelist()), 1)
        # No directory-link traversal even if the link points to valid ZIPs.
        destination = self.root / "other"
        (self.base / "samples").rename(destination)
        (self.base / "samples").symlink_to(destination, target_is_directory=True)
        archive, _ = self.export(True)
        self.assertEqual(archive.namelist(), [])

    def test_training_cli_does_not_collect_any_ordinary_logs(self):
        sample = self.evidence("samples")
        private = self.root / "var/log/messages"
        private.parent.mkdir(parents=True)
        private.write_text("private fixture")
        code = (
            "import runpy,sys,pathlib; m=runpy.run_path(sys.argv.pop(1)); "
            "root=pathlib.Path(sys.argv.pop(1)); sys.exit(m['main'](root))")
        result = subprocess.run(
            [sys.executable, "-B", "-c", code, str(COLLECTOR_PATH),
             str(self.root), "--print-watch-training"], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        with zipfile.ZipFile(io.BytesIO(result.stdout)) as archive:
            self.assertEqual(set(archive.namelist()), {
                "summary.txt", f"print-watch/evidence/samples/{sample.name}"})
            self.assertIn(b"no ordinary logs", archive.read("summary.txt"))


class LocalPrinter:
    """Local protocol fixture; all motion writes stay in a Python tuple."""

    def __init__(self, model="K2Plus"):
        self.model = model
        self.position = (42., 60., 120.)
        self.commands = []
        self.camera_requests = 0
        self.camera_fail_at = None
        self.fail_move = False
        self.status = {
            "toolhead": {"axis_minimum": [-4, -6.2, -3, 0],
                         "axis_maximum": [352.5, 400, 352.5, 0],
                         "homed_axes": "xyz"},
            "motion_report": {"live_position": [], "live_velocity": 0.,
                              "live_extruder_velocity": 0.},
            "print_stats": {"state": "standby"},
            "virtual_sdcard": {"is_active": False, "retrying_bed_inspection": False},
            "pause_resume": {"is_paused": False},
            "gcode_move": {"gcode_position": [], "homing_origin": [0, 0, 0, 0],
                           "speed_factor": 1.},
            "print_watch": {"active": False, "blocked": False, "print_active": False,
                            "no_extrusion_parking": False},
            "bed_mesh": {"mesh_matrix": []},
            "extruder": {"target": 0, "temperature": 23},
            "heater_bed": {"target": 0, "temperature": 24},
            "heater_generic chamber_heater": {"target": 0, "temperature": 24},
            "heaters": {"available_heaters": ["extruder", "heater_bed",
                                                "heater_generic chamber_heater"]},
            "output_pin chamber_led": {"value": 1},
            "idle_timeout": {"state": "Ready"},
            "motor_control": {"motor_ready": True, "is_homing": False,
                              "cut": {"active": False}},
            "configfile": {"save_config_pending": False},
            "box": {"operation": None, "recovery": {"blocked": False},
                    "data_ready": True},
            "box_api": {"active_request_id": None, "backend_ready": True},
        }
        self.ready = True
        self.queue = []

    def request(self, path, script=None):
        parsed = urlsplit(path)
        if parsed.path == "/printer/info":
            return {"state": "ready" if self.ready else "shutdown"}
        if parsed.path == "/server/job_queue/status":
            return {"queued_jobs": self.queue}
        if parsed.path == "/printer/objects/list":
            return {"objects": list(self.status)}
        if parsed.path == "/printer/objects/query":
            status = copy.deepcopy(self.status)
            status["motion_report"]["live_position"] = [*self.position, 0.]
            status["gcode_move"]["gcode_position"] = [*self.position, 0.]
            fields = parse_qs(parsed.query)
            return {"status": {name: {key: value for key, value in status[name].items()
                                      if key in keys[0].split(",")}
                               for name, keys in fields.items() if name in status}}
        if parsed.path == "/printer/gcode/script" and script is not None:
            lines = script.splitlines()
            if not re.fullmatch(r"SAVE_GCODE_STATE NAME=K2_BED_CAPTURE_[0-9a-f]{32}", lines[0]):
                raise AssertionError("Unexpected state save")
            if lines[1] != "G90" or lines[3] != "M400" or not lines[4].endswith(" MOVE=0"):
                raise AssertionError("Unexpected movement script")
            command = lines[2]
            self.commands.append(command)
            if self.fail_move:
                raise COLLECTOR["CaptureStop"]("Movement result unavailable")
            if not re.fullmatch(r"G1 (?:Z[0-9.]+|X175 Y340) F(?:300|900|1800)", command):
                raise AssertionError(f"Unsafe test movement {command!r}")
            position = list(self.position)
            for axis, value in re.findall(r"([XYZ])([0-9.]+)", command):
                position["XYZ".index(axis)] = float(value)
            self.position = tuple(position)
            return "ok"
        raise AssertionError(f"Unexpected local request {path}")


class CaptureTests(unittest.TestCase):
    def printer(self, fixture):
        printer = COLLECTOR["CapturePrinter"](fixture.model)
        printer.request = fixture.request
        return printer

    def capture(self, fixture, sweep=True, fetch=None):
        output = io.BytesIO()
        with patch("time.sleep"), redirect_stderr(io.StringIO()), \
                zipfile.ZipFile(output, "w") as archive:
            status = COLLECTOR["capture_bed"](
                archive, sweep=sweep, printer=self.printer(fixture),
                fetch=fetch or (lambda: JPEG), model=fixture.model)
        archive = zipfile.ZipFile(io.BytesIO(output.getvalue()))
        self.assertIsNone(archive.testzip())
        return status, archive, json.loads(archive.read("manifest.json"))

    def test_full_plus_sweep_exact_protocol_and_no_recovery_move(self):
        fixture = LocalPrinter()
        status, archive, manifest = self.capture(fixture)
        self.assertEqual(status, 0)
        self.assertEqual(manifest["saved"], 81)
        self.assertEqual(len(archive.namelist()), 82)
        targets = list(COLLECTOR["sweep_targets"]())
        self.assertEqual([f["z_mm"] for f in manifest["frames"]], [z for z, _ in targets])
        self.assertEqual(fixture.commands[:2], ["G1 Z350 F300", "G1 X175 Y340 F1800"])
        self.assertEqual(fixture.commands[2:], [f"G1 Z{z:g} F{f:g}" for z, f in targets[1:]])
        self.assertEqual(fixture.position, (175., 340., 25.))
        self.assertEqual(archive.read("frame-0081.jpg"), JPEG)
        self.assertEqual(sum(1 for z, _ in targets if z == 100), 1)

    def test_no_motion_for_invalid_preflight(self):
        mutations = [
            lambda f: setattr(f, "ready", False),
            lambda f: setattr(f, "queue", [{"job_id": "fixture"}]),
            lambda f: f.status["print_stats"].update(state="printing"),
            lambda f: f.status["pause_resume"].update(is_paused=True),
            lambda f: f.status["virtual_sdcard"].update(is_active=True),
            lambda f: f.status["print_watch"].update(active=True),
            lambda f: f.status["motor_control"].update(is_homing=True),
            lambda f: f.status["motor_control"]["cut"].update(active=True),
            lambda f: f.status["configfile"].update(save_config_pending=True),
            lambda f: f.status["idle_timeout"].update(state="Printing"),
            lambda f: f.status["toolhead"].update(homed_axes="xy"),
            lambda f: f.status["toolhead"].update(axis_maximum=[300, 300, 300]),
            lambda f: f.status["bed_mesh"].update(mesh_matrix=[[0]]),
            lambda f: f.status["gcode_move"].update(homing_origin=[0, 0, .2, 0]),
            lambda f: f.status["gcode_move"].update(speed_factor=float("nan")),
            lambda f: f.status["heater_generic chamber_heater"].update(target=50),
            lambda f: f.status["heaters"].update(available_heaters=["extruder", "heater_bed", "missing_heater"]),
            lambda f: f.status["heaters"].update(available_heaters=["heater_bed"]),
            lambda f: f.status["heater_bed"].update(temperature=55),
            lambda f: f.status["output_pin chamber_led"].update(value=0),
            lambda f: f.status["box_api"].update(active_request_id="fixture"),
            lambda f: f.status["box"].update(operation={"state": "running"}),
            lambda f: f.status["motion_report"].update(live_velocity=.2),
            lambda f: f.status.pop("toolhead"),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                fixture = LocalPrinter()
                mutate(fixture)
                status, _, report = self.capture(fixture)
                self.assertEqual(status, 1)
                self.assertEqual(report["saved"], 0)
                self.assertEqual(fixture.commands, [])

    def test_camera_failure_before_movement_and_after_first_frame(self):
        fixture = LocalPrinter()

        def fail():
            raise COLLECTOR["CaptureStop"]("Camera snapshot failed")

        status, _, report = self.capture(fixture, fetch=fail)
        self.assertEqual((status, report["saved"], fixture.commands), (1, 0, []))
        fixture = LocalPrinter()
        images = iter((JPEG, JPEG))

        def later_failure():
            return next(images, None) or fail()

        status, _, report = self.capture(fixture, fetch=later_failure)
        self.assertEqual((status, report["saved"]), (1, 1))
        self.assertEqual(fixture.commands, ["G1 Z350 F300", "G1 X175 Y340 F1800",
                                             "G1 Z344 F900"])

    def test_failed_move_never_retried_or_recovered(self):
        fixture = LocalPrinter()
        fixture.fail_move = True
        status, _, report = self.capture(fixture)
        self.assertEqual((status, report["saved"]), (1, 0))
        self.assertEqual(fixture.commands, ["G1 Z350 F300"])

    def test_failed_transfer_stops_before_another_move(self):
        class FailedPipe(io.BytesIO):
            def flush(self):
                raise BrokenPipeError("fixture disconnected")

        fixture = LocalPrinter()
        with patch("time.sleep"), redirect_stderr(io.StringIO()):
            with self.assertRaises(BrokenPipeError):
                with zipfile.ZipFile(FailedPipe(), "w") as archive:
                    COLLECTOR["capture_bed"](
                        archive, sweep=True, printer=self.printer(fixture),
                        fetch=lambda: JPEG, model=fixture.model)
        self.assertEqual(fixture.commands, ["G1 Z350 F300", "G1 X175 Y340 F1800"])

    def test_camera_response_rejects_invalid_type_truncation_and_oversize(self):
        class Response(io.BytesIO):
            status = 200

            def __init__(self, body, content_type, length):
                super().__init__(body)
                self.headers = {"Content-Type": content_type,
                                "Content-Length": str(length)}

            def getheader(self, name, default=None):
                return self.headers.get(name, default)

        from unittest.mock import Mock
        cases = [(JPEG, "text/plain", len(JPEG)),
                 (JPEG[:-2], "image/jpeg", len(JPEG)),
                 (JPEG, "image/jpeg", COLLECTOR["MAX_JPEG"] + 1),
                 (JPEG[:-2], "image/jpeg", len(JPEG) - 2)]
        for data, mime, length in cases:
            with self.subTest(mime=mime, length=length):
                connection = Mock()
                connection.getresponse.return_value = Response(data, mime, length)
                with patch("http.client.HTTPConnection", return_value=connection):
                    with self.assertRaises(COLLECTOR["CaptureStop"]):
                        COLLECTOR["snapshot"]()
                connection.close.assert_called_once()

    def test_successful_move_waits_for_own_idle_transition(self):
        fixture = LocalPrinter()
        printer = self.printer(fixture)
        original = printer.check
        settled = iter(("Printing", "Ready"))

        def check(**kwargs):
            if kwargs.get("own_move"):
                return fixture.position, next(settled)
            return original(**kwargs)

        printer.check = check
        with patch("time.sleep") as sleep:
            actual = printer.move("G1 Z350 F300", fixture.position, (42., 60., 350.))
        self.assertEqual(actual, (42., 60., 350.))
        self.assertEqual(fixture.commands, ["G1 Z350 F300"])
        self.assertEqual(sleep.call_args_list[0].args, (.4,))
        self.assertEqual(sleep.call_args_list[1].args, (.1,))

    def test_pro_auto_rejected_but_manual_photo_has_no_moves(self):
        fixture = LocalPrinter("K2Pro")
        status, _, report = self.capture(fixture)
        self.assertEqual((status, report["saved"], fixture.commands), (1, 0, []))
        status, archive, report = self.capture(fixture, sweep=False)
        self.assertEqual((status, report["saved"], fixture.commands), (0, 1, []))
        self.assertEqual(report["frames"][0]["z_mm"], 120.)
        self.assertEqual(archive.read("frame-0001.jpg"), JPEG)

    def test_cli_requires_explicit_confirmation_and_no_log_groups(self):
        for args in (["--bed-sweep"], ["--confirm-empty-bed"],
                     ["--bed-sweep", "--confirm-empty-bed", "klipper"],
                     ["--print-watch-training", "print-watch"],
                     ["--bed-photo", "--bed-sweep"]):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, "-B", str(COLLECTOR_PATH), *args],
                                        capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")

    def test_real_cli_binary_stream_and_ordinary_local_http_commands(self):
        fixture = LocalPrinter()

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def reply(self, data, content_type="application/json", status=200):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == COLLECTOR["CAMERA_ROUTE"]:
                    fixture.camera_requests += 1
                    self.reply(JPEG, "image/jpeg")
                    return
                self.reply(json.dumps({"result": fixture.request(self.path)}).encode())

            def do_POST(self):
                length = int(self.headers["Content-Length"])
                script = json.loads(self.rfile.read(length))["script"]
                self.reply(json.dumps({"result": fixture.request(self.path, script)}).encode())

        with tempfile.TemporaryDirectory() as path, \
                http.server.HTTPServer(("127.0.0.1", 0), Handler) as httpd, \
                socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as model_socket:
            model_path = str(Path(path) / "system.sock")
            model_socket.bind(model_path)
            model_socket.listen(1)

            def serve_model():
                with model_socket.accept()[0] as conn, conn.makefile("rb") as stream:
                    request = json.loads(stream.readline())
                    self.assertEqual(request, {"version": 1, "method": "factory.model"})
                    conn.sendall(b'{"result":{"model":"K2Plus"}}\n')

            daemon = threading.Thread(target=httpd.serve_forever, daemon=True)
            identity = threading.Thread(target=serve_model, daemon=True)
            daemon.start()
            identity.start()
            self.addCleanup(daemon.join, 1)
            code = (
                "import runpy,sys; m=runpy.run_path(sys.argv.pop(1)); "
                "g=m['main'].__globals__; p=int(sys.argv.pop(1)); "
                "g.update(MOONRAKER_PORT=p,CAMERA_PORT=p,SYSTEM_SOCKET=sys.argv.pop(1),"
                "SWEEP_LOCK=sys.argv.pop(1)); g['time'].sleep=lambda _:None; "
                "sys.exit(m['main']())")
            try:
                result = subprocess.run(
                    [sys.executable, "-B", "-c", code, str(COLLECTOR_PATH),
                     str(httpd.server_port), model_path, str(Path(path) / "sweep.lock"),
                     "--bed-sweep", "--confirm-empty-bed"],
                    capture_output=True, timeout=30)
            finally:
                httpd.shutdown()
                identity.join(1)
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            self.assertIn(b"Photo 81/81", result.stderr)
            self.assertEqual(fixture.camera_requests, 82)
            with zipfile.ZipFile(io.BytesIO(result.stdout)) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(json.loads(archive.read("manifest.json"))["saved"], 81)
                self.assertEqual(archive.read("frame-0001.jpg"), JPEG)
            self.assertEqual(fixture.commands[0], "G1 Z350 F300")
            self.assertEqual(fixture.commands[-1], "G1 Z25 F300")


if __name__ == "__main__":
    unittest.main()
