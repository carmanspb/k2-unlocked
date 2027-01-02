"""Verify packaged Hardware Bus staging and actual readiness semantics."""
import os
import io
import sys
from pathlib import Path
import socket
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

import guest_runtime as runtime
import report


class GuestRuntimeTest(unittest.TestCase):
    def test_legacy_and_incomplete_native_pair(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            self.assertFalse(runtime.native_pair(root))
            database = root / 'installed'
            database.write_text('P:k2-unlocked-hardware-bus\n')
            with self.assertRaisesRegex(ValueError, 'Incomplete selected'):
                runtime.selected_native_pair(root, database)
            database.write_text('P:k2-unlocked-hardware-bus\nP:k2-hardware-bus\n')
            with self.assertRaisesRegex(ValueError, 'does not match'):
                runtime.selected_native_pair(root, database)
            files = (runtime.CLIENT, runtime.BUS, runtime.SERVICE, *runtime.POLICIES)
            for path in files:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('test')
                if path != files[-1]:
                    with self.assertRaisesRegex(ValueError, 'Incomplete packaged'):
                        runtime.native_pair(root)
            with self.assertRaisesRegex(ValueError, 'not executable'):
                runtime.native_pair(root)
            (root / runtime.BUS).chmod(0o755)
            self.assertTrue(runtime.native_pair(root))
            self.assertTrue(runtime.selected_native_pair(root, database))
            database.write_text('P:k2-unlocked-klipper\n')
            with self.assertRaisesRegex(ValueError, 'does not match'):
                runtime.selected_native_pair(root, database)

    def test_packaged_member_extracted(self):
        scripts = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as name:
            work = Path(name)
            source = work / 'installed'
            for directory in ('bin', 'lib', 'etc', 'sbin', 'usr/lib', 'usr/bin'):
                (source / directory).mkdir(parents=True, exist_ok=True)
            (source / 'usr/bin/python3').touch()
            binary = source / runtime.BUS
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b'packaged test member')
            binary.chmod(0o755)
            with tarfile.open(work / 'installed.tar', 'w') as archive:
                archive.add(source, arcname='.')
            fork = work / 'fork/tools/k2-klipper'
            fork.mkdir(parents=True)
            (fork / 'run.py').touch()
            subprocess.run(['bash', scripts / 'prepare.sh'], cwd=work, check=True)
            staged = work / 'root' / runtime.BUS
            self.assertEqual(staged.read_bytes(), binary.read_bytes())
            self.assertTrue(staged.stat().st_mode & 0o100)


    def test_report_requires_persistent_structured_ready_record(self):
        ready = 'K2 STEP hardware bus ready\n'
        log = 'k2-bus event=transport_ready mono_ns=123 build=' + 'a' * 40 + ' abi=4\n'
        self.assertEqual(report.hardware_bus_record(ready, '[kernel] something\n'), {})
        self.assertEqual(report.hardware_bus_record('', log), {})
        self.assertEqual(report.hardware_bus_record(ready, log), dict(build='a' * 40, abi=4))

    def test_startup_owner_loss_only_kills_after_valid_receiver_ack(self):
        daemon, klippy = Mock(), Mock()
        daemon.poll.return_value = klippy.poll.return_value = None
        daemon.wait.return_value = 1
        klippy.wait.return_value = -9
        klippy.pid = 123
        fake_run = Mock()
        fake_run.require.side_effect = lambda condition, reason: (
            None if condition else self.fail(reason))
        fake_run.rpc.return_value = dict(status={
            'motor_control': dict(motor_ready=False),
            'box': dict(startup_phase='discovering'),
            'serial_485 serial485': dict(connected=True, client_generation=1),
            'virtual_sdcard': dict(is_active=False)})
        endpoint = Mock()
        endpoint.__enter__ = Mock(return_value=endpoint)
        endpoint.__exit__ = Mock(return_value=False)
        endpoint.connect.side_effect = ConnectionRefusedError
        native_log = 'k2-bus event=transport_fault epoch=2 job=3 address=1 fn=162 reason=6\n'
        from bus_faults import OWNER_LOSS_ACK
        with (patch.dict(sys.modules, run=fake_run),
              patch.object(runtime.select, 'select', return_value=([1], [], [])),
              patch.object(runtime.sys, 'stdin', io.StringIO(OWNER_LOSS_ACK + 'x'*64 + '\n'))):
            with self.assertRaisesRegex(AssertionError, 'Invalid startup receiver ACK'):
                runtime.startup_owner_loss(daemon, klippy, 'startup-owner-loss')
            klippy.kill.assert_not_called()
        with (patch.dict(sys.modules, run=fake_run),
              patch.object(runtime.select, 'select', return_value=([1], [], [])),
              patch.object(runtime.sys, 'stdin', io.StringIO(OWNER_LOSS_ACK + 'a'*64 + '\n')),
              patch.object(Path, 'read_bytes', return_value=b'klippy.py'),
              patch.object(Path, 'read_text', return_value=native_log),
              patch.object(runtime.socket, 'socket', return_value=endpoint)):
            self.assertEqual(runtime.startup_owner_loss(daemon, klippy, 'startup-owner-loss'), 0)
            klippy.kill.assert_called_once()
            daemon.kill.assert_not_called()

    def test_readiness_requires_pipe_and_live_socket(self):
        with tempfile.TemporaryDirectory() as name, socket.socket(socket.AF_UNIX) as endpoint:
            directory = Path(name)
            endpoint.bind(str(directory / 'control.sock'))
            daemon = Mock()
            daemon.poll.return_value = None
            with patch.object(runtime, 'RUNTIME', directory):
                r, w = os.pipe()
                try:
                    with self.assertRaisesRegex(RuntimeError, 'did not report'):
                        runtime.await_ready(r, daemon, timeout=0)
                    os.write(w, b'\n')
                    runtime.await_ready(r, daemon, timeout=0)
                    daemon.poll.return_value = 1
                    os.write(w, b'\n')
                    with self.assertRaisesRegex(RuntimeError, 'did not report'):
                        runtime.await_ready(r, daemon, timeout=0)
                    daemon.poll.return_value = None
                    (directory / 'control.sock').unlink()
                    os.write(w, b'\n')
                    with self.assertRaisesRegex(RuntimeError, 'socket missing'):
                        runtime.await_ready(r, daemon, timeout=0)
                    os.close(w)
                    w = None
                    with self.assertRaisesRegex(RuntimeError, 'did not report'):
                        runtime.await_ready(r, daemon, timeout=0)
                finally:
                    os.close(r)
                    if w is not None:
                        os.close(w)


if __name__ == '__main__':
    unittest.main()
