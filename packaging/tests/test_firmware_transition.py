"""Keep release transition evidence and modeled boundaries distinct."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import firmware_transition as transition


class FirmwareTransitionTest(unittest.TestCase):
    def test_same_channel_requires_newer_firmware(self):
        for a, b in [('5.6.0', '5.12.0'), ('5.9.1-beta.1', '5.12.0-beta.1'),
                     ('5.11.0-alpha.1', '5.11.0-alpha.2')]:
            with self.subTest(source=a, target=b):
                self.assertTrue(transition.transition_channel(a, b))
        with self.assertRaisesRegex(ValueError, 'selected channel'):
            transition.transition_channel('5.6.0', '5.11.0-alpha.1')
        self.assertFalse(transition.transition_channel('5.6.0', '5.11.0-alpha.1', True))
        for a, b in [('5.6.0', '5.6.0'), ('5.9.1-beta.2', '5.9.1-beta.1')]:
            with self.assertRaisesRegex(ValueError, 'not a newer release'):
                transition.transition_channel(a, b)

    def test_published_source_selects_same_signed_channel_and_exact_release(self):
        asset = {'name': 'k2-unlocked-v5.9.1-beta.1.zip'}
        release = {'tag_name': 'v5.9.1-beta.1', 'draft': False, 'assets': [asset]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def offer(url, path, limit):
                self.assertIn('/firmware/beta/latest.json', url)
                path.write_text(json.dumps({'version': '5.9.1-beta.1'}))
            with (patch.object(transition, 'download_offer_file', side_effect=offer),
                  patch.object(transition.subprocess, 'run') as verify,
                  patch.object(transition.subprocess, 'check_output', side_effect=lambda _: json.dumps(release).encode()),
                  patch.object(transition, 'download') as download):
                archive, metadata, signature = transition.retrieve_previous('5.12.0-beta.1', root)
                self.assertEqual((metadata.name, signature.name), ('latest.json', 'latest.json.sig'))
                self.assertEqual(archive.name, asset['name'])
                download.assert_called_once_with(asset, archive, 512 << 20)
                self.assertIn('-verify', verify.call_args.args[0])
                release['draft'] = True
                with self.assertRaisesRegex(ValueError, 'not published'):
                    transition.retrieve_previous('5.12.0-beta.1', root)
                self.assertEqual(download.call_count, 1)
        with self.assertRaisesRegex(ValueError, 'selected channel'):
            transition.transition_channel('5.9.1-beta.1', '5.12.0')

    def test_legacy_and_new_pair_are_disjoint(self):
        image = Path('fixture-image')
        entries = {'k2-unlocked-klipper': {}}
        with patch.object(transition, 'installed_file', return_value=b'need k2-application-settings'):
            self.assertFalse(transition.bus_pair(entries, image))
        partial = dict(entries, **{'k2-hardware-bus': {}})
        with self.assertRaisesRegex(ValueError, 'Incomplete Hardware Bus'):
            transition.bus_pair(partial, image)
        paired = {'k2-unlocked-klipper': {'D': 'k2-unlocked-hardware-bus'},
                  'k2-unlocked-hardware-bus': {'D': 'k2-hardware-bus'},
                  'k2-hardware-bus': {}}
        payloads = {'etc/init.d/k2-klipper': b'need k2-application-settings k2-hardware-bus',
                    'etc/init.d/k2-hardware-bus': b'--ready-fd 3',
                    'usr/sbin/k2-hardware-bus': b'\x7fELFfixture',
                    'usr/lib/k2-unlocked/klipper/klippy/extras/k2_hardware_bus_client.py': b'client',
                    'etc/k2-unlocked/hardware-bus/recovery-v1.conf': b'policy',
                    'etc/k2-unlocked/hardware-bus/readiness-v1.conf': b'policy'}
        with patch.object(transition, 'installed_file', side_effect=lambda _, name: payloads[name]):
            self.assertTrue(transition.bus_pair(paired, image))
            with self.assertRaisesRegex(ValueError, 'Legacy Klipper unexpectedly'):
                transition.bus_pair(entries, image)
            payloads['etc/k2-unlocked/hardware-bus/readiness-v1.conf'] = b''
            with self.assertRaisesRegex(ValueError, 'Missing bus policy'):
                transition.bus_pair(paired, image)

    def test_model_never_writes_selected_fallback(self):
        for slot, fallback in [('A', 'B'), ('B', 'A')]:
            storage = transition.ModeledStorage(slot)
            storage.select(fallback)
            with self.assertRaisesRegex(ValueError, 'Writing selected fallback'):
                storage.write_and_verify(fallback, 'boot.img', Path('boot.img'), {'size': 1})
            storage.write_and_verify(slot, 'boot.img', Path('boot.img'), {'size': 1})
            storage.trial(slot)
            self.assertEqual(storage.events, [('select', fallback),
                                              ('modeled-write', slot, 'boot.img'), ('trial', slot)])


if __name__ == '__main__':
    unittest.main()
