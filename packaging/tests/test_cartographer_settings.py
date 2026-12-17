"""Model-aware Cartographer defaults use the existing settings service contract."""
import io
import json
from pathlib import Path
import sys
import tarfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stage_trial_rootfs import add_apk_configuration, add_configuration, APP_SERVICES, DEFAULTS
from trial_tree import Overlay, names


class CartographerSettings(unittest.TestCase):
    def packaged_files(self):
        files = {DEFAULTS + 'klipper/' + model + '.cfg': b'printer' for model in ('K2Plus', 'K2Pro')}
        files.update({DEFAULTS + 'klipper/cartographer-' + model + '.cfg': model.encode()
                      for model in ('K2Plus', 'K2Pro')})
        files[DEFAULTS + 'klipper/cartographer-macros.cfg'] = b'shared macros'
        files.update({DEFAULTS + name: b'fixture' for name in (
            'moonraker/moonraker.conf', 'camera/camera.json', 'touchscreen/touchscreen.cfg')})
        files.update({'etc/nginx/' + name: b'fixture' for name in (
            'http.d/k2-unlocked.conf', 'snippets/k2-creality-print.conf',
            'snippets/k2-proxy.conf', 'snippets/k2-web.conf')})
        return files

    def stage(self, files, function):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode='w') as archive:
            for name, content in files.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(content)
                archive.addfile(entry, io.BytesIO(content))
        data.seek(0)
        with tarfile.open(fileobj=data) as archive:
            overlay = Overlay()
            function(overlay, (archive, names(archive)))
            return json.load(overlay.entries[DEFAULTS + 'settings.json'][1]())

    def check_selection(self, rows):
        selected = [row for row in rows if row['target'] == 'cartographer.cfg']
        self.assertEqual(selected, [{'source': 'klipper/cartographer-{model}.cfg',
                                     'target': 'cartographer.cfg'}])
        for model in ('K2Plus', 'K2Pro'):
            self.assertEqual(selected[0]['source'].replace('{model}', model),
                             'klipper/cartographer-' + model + '.cfg')
        self.assertIn({'source': 'klipper/cartographer-macros.cfg',
                       'target': 'cartographer-macros.cfg'}, rows)
        self.assertFalse(any('cartographer-model' in row['target'] for row in rows))
        self.assertFalse(any(row['target'].endswith(('cartographer-K2Plus.cfg', 'cartographer-K2Pro.cfg'))
                             for row in rows))

    def test_apk_installs_one_selected_profile_under_the_shared_name(self):
        self.check_selection(self.stage(self.packaged_files(), add_apk_configuration))

    def test_apk_selects_camera_resolution_from_factory_model(self):
        files = self.packaged_files()
        del files[DEFAULTS + 'camera/camera.json']
        for model in ('K2Plus', 'K2Pro'):
            files[DEFAULTS + f'camera/{model}.json'] = model.encode()
        rows = self.stage(files, add_apk_configuration)
        self.assertIn({'source': 'camera/{model}.json', 'target': 'k2-unlocked-services/camera.json'}, rows)
        del files[DEFAULTS + 'camera/K2Pro.json']
        with self.assertRaisesRegex(ValueError, 'Missing camera model default'):
            self.stage(files, add_apk_configuration)

    def test_bridge_without_manifest_prefers_cfg_and_supports_old_feeds(self):
        files = self.packaged_files()
        for name in ("creality-bridge.json", "creality-bridge.cfg"):
            source = "creality-bridge/" + name
            files[DEFAULTS + source] = b"bridge"
            rows = self.stage(files, add_apk_configuration)
            self.assertEqual([row for row in rows if row["source"].startswith("creality-bridge/")],
                             [{"source": source, "target": "k2-unlocked-services/" + name}])

    def test_assembly_uses_package_owned_manifests(self):
        files = self.packaged_files()
        del files[DEFAULTS + 'camera/camera.json']
        for model in ('K2Plus', 'K2Pro'):
            files[DEFAULTS + f'camera/{model}.json'] = model.encode()
        files[DEFAULTS + 'creality-bridge/creality-bridge.cfg'] = b'bridge'
        scopes = {
            'printer': [
                {'source': 'klipper/{model}.cfg', 'target': 'printer.cfg'},
                {'source': 'klipper/cartographer-{model}.cfg', 'target': 'cartographer.cfg'},
                {'source': 'klipper/cartographer-macros.cfg', 'target': 'cartographer-macros.cfg'},
            ],
            'moonraker': [{'source': 'moonraker/moonraker.conf', 'target': 'moonraker.conf'}],
            'camera': [{'source': 'camera/{model}.json', 'target': 'k2-unlocked-services/camera.json'}],
            'touchscreen': [{'source': 'touchscreen/touchscreen.cfg', 'target': 'k2-unlocked-services/touchscreen.cfg'}],
            'creality-bridge': [{'source': 'creality-bridge/creality-bridge.cfg',
                                'target': 'k2-unlocked-services/creality-bridge.cfg'}],
        }
        for scope, rows in scopes.items():
            files[DEFAULTS + 'manifests/' + scope + '.json'] = json.dumps(rows).encode()
        actual = self.stage(files, add_apk_configuration)
        self.check_selection(actual)
        self.assertIn(scopes['creality-bridge'][0], actual)
        del files[DEFAULTS + 'manifests/camera.json']
        with self.assertRaisesRegex(ValueError, 'Missing package settings manifest: camera'):
            self.stage(files, add_apk_configuration)

    def test_partial_model_pair_is_rejected(self):
        files = self.packaged_files()
        del files[DEFAULTS + 'klipper/cartographer-K2Pro.cfg']
        with self.assertRaisesRegex(ValueError, 'Missing Cartographer model default'):
            self.stage(files, add_apk_configuration)

    def test_model_profiles_require_the_shared_macros_payload(self):
        files = self.packaged_files()
        del files[DEFAULTS + 'klipper/cartographer-macros.cfg']
        with self.assertRaisesRegex(ValueError, 'Missing Cartographer macros default'):
            self.stage(files, add_apk_configuration)

    def test_older_shared_profile_remains_compatible(self):
        files = {name: data for name, data in self.packaged_files().items()
                 if 'cartographer-' not in name}
        files[DEFAULTS + 'klipper/cartographer.cfg'] = b'shared legacy profile'
        rows = self.stage(files, add_apk_configuration)
        self.assertIn({'source': 'klipper/cartographer.cfg', 'target': 'cartographer.cfg'}, rows)

    def test_legacy_assembly_uses_the_same_selection(self):
        files = {f'services/init.d/{name}': b'#!/bin/sh\n' for name in APP_SERVICES}
        for model in ('k2-plus', 'k2-pro'):
            files[f'printer/klipper/models/{model}.cfg'] = b'printer'
            files[f'printer/klipper/models/cartographer-{model}.cfg'] = model.encode()
        files['printer/klipper/cartographer-macros.cfg'] = b'shared macros'
        files.update({name: b'fixture' for name in (
            'printer/moonraker/moonraker.conf', 'printer/camera/camera.json',
            'printer/touchscreen/touchscreen.cfg', 'services/fluidd/config.json',
            'services/mainsail/config.json', 'services/nginx/k2-unlocked.conf')})
        self.check_selection(self.stage(files, add_configuration))
