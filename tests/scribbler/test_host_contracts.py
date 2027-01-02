import unittest
import host_contracts as h


class HostContractTest(unittest.TestCase):
    def test_exact_verdict_requires_selected_test_pass(self):
        mapping={'case': ('test_a.Tests.test_good',)}
        self.assertEqual(h.require_tests('test_good (test_a.Tests.test_good) ... ok\n',mapping),['test_a.Tests.test_good'])
        self.assertEqual(h.require_tests('test_good (test_a.Tests.test_good) ... WARNING:root:expected\nTraceback...\nok\n',mapping),['test_a.Tests.test_good'])
        with self.assertRaises(ValueError):
            h.require_tests('test_good (test_a.Tests.test_good) ... ok\ntest_good (test_a.Tests.test_good) ... FAIL\n', mapping)
        for log in ('OK\n','test_good (test_a.Tests.test_good) ... skipped\n','test_other (test_a.Tests.test_other) ... ok\n'):
            with self.assertRaises(ValueError):
                h.require_tests(log,mapping)

    def test_host_receipt_is_separate_and_exact(self):
        sources={'native':'a'*40,'policy':'b'*40,'klipper':'c'*40}
        receipt=dict(scope='host-native-pty-and-application-only',passed=True,sources=sources,
                     tests={'native':h.selectors(h.NATIVE),'klipper':h.selectors(h.KLIPPER)},
                     log_sha256={'native':'a'*64,'klipper':'b'*64})
        self.assertTrue(h.verify(receipt,sources))
        self.assertFalse(h.verify(dict(receipt,scope='genuine-stock'),sources))
        self.assertFalse(h.verify(dict(receipt,tests={'native':[],'klipper':[]}),sources))
        self.assertFalse(h.verify(receipt,dict(sources,native='d'*40)))

    def test_receipt_reparses_exact_host_artifact(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import json
        def log(ids):
            return '\n'.join(f'{name.rsplit(".",1)[-1]} ({name}) ... ok' for name in ids)+'\n'
        sources={'native':'a'*40,'policy':'b'*40,'klipper':'c'*40}
        with TemporaryDirectory() as directory:
            p=Path(directory)
            native=p/'native-contracts.log'; klipper=p/'klipper-contracts.log'
            native.write_text(log(h.selectors(h.NATIVE))); klipper.write_text(log(h.selectors(h.KLIPPER)))
            receipt=dict(scope='host-native-pty-and-application-only',passed=True,sources=sources,
                         tests={'native':h.selectors(h.NATIVE),'klipper':h.selectors(h.KLIPPER)},
                         log_sha256={'native':h.digest(native),'klipper':h.digest(klipper)})
            path=p/'host-contracts.json';path.write_text(json.dumps(receipt))
            self.assertTrue(h.verify_artifact(path,sources))
            native.write_text('OK\n')
            self.assertFalse(h.verify_artifact(path,sources))
