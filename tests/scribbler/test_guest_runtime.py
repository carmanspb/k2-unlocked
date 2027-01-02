"""Verify packaged Hardware Bus staging and actual readiness semantics."""
import os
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
