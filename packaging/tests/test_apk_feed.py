"""Validate complete Platform feed publication bundles."""

import importlib.util
import os
import subprocess
import sys
from unittest.mock import call, patch
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "apk_feed.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("publisher", SCRIPT)
PUBLISHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PUBLISHER)


class PrintWatchInventoryTests(unittest.TestCase):
    def test_current_and_legacy_model_inventories(self):
        base = PUBLISHER.EXPECTED_PACKAGES
        bed = PUBLISHER.BED_DEBRIS_MODEL
        failed = PUBLISHER.FAILED_PRINT_MODEL
        self.assertTrue(PUBLISHER.valid_inventory(base | {bed, failed}))
        self.assertTrue(PUBLISHER.valid_inventory(base | {bed}))
        self.assertTrue(PUBLISHER.valid_inventory(base))
        self.assertFalse(PUBLISHER.valid_inventory(base | {failed}))
        self.assertFalse(PUBLISHER.valid_inventory(base | {bed, failed, "unexpected"}))
        pair = PUBLISHER.HARDWARE_BUS_PACKAGES
        self.assertTrue(PUBLISHER.valid_inventory(base | pair | {bed, failed}))
        self.assertTrue(PUBLISHER.valid_inventory(base | pair | {"k2-timelapse"}))
        for name in pair:
            self.assertFalse(PUBLISHER.valid_inventory(base | {name}))
        self.assertFalse(PUBLISHER.valid_inventory(base | pair | {"unexpected"}))


class BuilderImageTests(unittest.TestCase):
    digest = "sha256:" + "a" * 64
    image = "alpine@" + digest
    mirror = "mirror.gcr.io/library/alpine@" + digest

    def test_reuse_pinned_local_image_or_mirror_without_pulling(self):
        for statuses, reference in (([0], self.image), ([1, 0], self.mirror)):
            with self.subTest(reference=reference), patch.object(
                PUBLISHER.subprocess, "run",
                side_effect=[subprocess.CompletedProcess([], status) for status in statuses],
            ), patch.object(PUBLISHER, "run") as pull:
                self.assertEqual(PUBLISHER.local_builder_image(self.image), reference)
                pull.assert_not_called()

    def test_registry_failure_falls_back_to_the_exact_digest(self):
        failure = subprocess.CalledProcessError(1, ("docker", "pull", self.image))
        with patch.object(PUBLISHER.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)), \
                patch.object(PUBLISHER, "run", side_effect=[failure, ""]) as pull:
            self.assertEqual(PUBLISHER.local_builder_image(self.image), self.mirror)
            self.assertEqual(pull.call_args_list, [
                call("docker", "pull", self.image),
                call("docker", "pull", self.mirror),
            ])

    def test_verify_uses_the_selected_local_reference_for_every_signature(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / PUBLISHER.ARCH).mkdir()
            (root / PUBLISHER.ARCH / "fixture.apk").touch()
            manifest = {"signing_key_sha256": "key", "builder_image": self.image}
            with patch.object(PUBLISHER, "local_builder_image", return_value=self.mirror), \
                    patch.object(PUBLISHER, "run") as docker:
                self.assertEqual(PUBLISHER.verify_signatures(root, manifest, "key"), self.mirror)
                self.assertEqual(docker.call_count, 2)
                for command in docker.call_args_list:
                    self.assertIn(self.mirror, command.args)
                    self.assertIn("--pull=never", command.args)

    def test_install_keeps_docker_options_and_their_values_together(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            approved = {"sha256": "feed", "release_tag": "platform-1.0.0-feed-1"}
            registry = {"channels": {"1": approved}, "signing_key_sha256": "key"}
            manifest = {
                "platform_version": "1.0.0",
                "platform_rootfs_sha256": "base",
                "packages": {name: {"version": "1.0.0-r0"} for name in PUBLISHER.EXPECTED_PACKAGES},
            }
            output = root / "rootfs.tar"
            with patch.object(PUBLISHER, "load_registry", return_value=registry), \
                    patch.object(PUBLISHER, "digest", side_effect=["feed", "base"]), \
                    patch.object(PUBLISHER, "unpack", return_value=manifest), \
                    patch.object(PUBLISHER, "verify_signatures", return_value=self.mirror), \
                    patch.object(PUBLISHER, "run", side_effect=lambda *_: (root / "installed-platform.tar").touch()) as docker:
                PUBLISHER.install(root / "platform.tar", root / "apk-feed.tar.gz", output, root)
            args = docker.call_args.args
            self.assertEqual(args[:8], (
                "docker", "run", "--rm", "--pull=never", "--network", "none",
                "-e", f"K2_REPOSITORY={PUBLISHER.repository_url('stable', '1')}",
            ))
            self.assertIn(self.mirror, args)
            self.assertTrue(output.is_file())

    def test_unpinned_images_fail_before_any_docker_command(self):
        with patch.object(PUBLISHER.subprocess, "run") as docker:
            with self.assertRaisesRegex(ValueError, "Invalid pinned Alpine"):
                PUBLISHER.local_builder_image("alpine:latest")
            docker.assert_not_called()


class PublicationTests(unittest.TestCase):
    def test_approved_version_and_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "armv7"
            folder.mkdir()
            package = folder / "k2-system-1.0.0-r0.apk"
            package.write_bytes(b"fixture")
            index = folder / "Packages.adb"
            index.write_bytes(b"index")
            keys = root / "keys"
            keys.mkdir()
            public_key = keys / "k2-unlocked.rsa.pub"
            public_key.write_bytes(b"fixture public key")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "schema_version": 1,
                "platform_version": "1.0.0",
                "architecture": "armv7",
                "signed": True,
                "signing_key_sha256": PUBLISHER.digest(public_key),
                "index_sha256": PUBLISHER.digest(index),
                "packages": {"k2-system": {
                    "asset": package.name, "sha256": PUBLISHER.digest(package),
                }},
            }))
            bundle = root / "apk-feed.tar.gz"
            with tarfile.open(bundle, "w:gz") as stream:
                stream.add(folder, arcname="armv7")
                stream.add(manifest, arcname="manifest.json")
                stream.add(keys, arcname="keys")
            sha = PUBLISHER.digest(bundle)
            approved = PUBLISHER.unpack(bundle, root / "valid", "1.0.0", sha)
            self.assertEqual(approved["platform_version"], "1.0.0")
            with self.assertRaisesRegex(ValueError, "approved public key"):
                PUBLISHER.verify_signatures(root / "valid", approved, "0" * 64)
            with self.assertRaisesRegex(ValueError, "Platform version"):
                PUBLISHER.unpack(bundle, root / "wrong-platform", "2.0.0", sha)
            with self.assertRaisesRegex(ValueError, "checksum"):
                PUBLISHER.unpack(bundle, root / "wrong-hash", "1.0.0", "0" * 64)

    def test_signed_bundle_cannot_supply_stale_pages_notes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            notes = root / "release-notes.json"
            notes.write_text("{}")
            bundle = root / "apk-feed.tar.gz"
            with tarfile.open(bundle, "w:gz") as stream:
                stream.add(notes, arcname=notes.name)
            with self.assertRaisesRegex(ValueError, "Unexpected APK bundle path"):
                PUBLISHER.unpack(bundle, root / "feed", "1.0.0", PUBLISHER.digest(bundle))

    def test_alpha_snapshot_uses_major_channel_and_custom_domain(self):
        self.assertEqual(PUBLISHER.parse_tag("platform-0.1.0-alpha.1-feed-1"),
                         ("0", "0.1.0-alpha.1", 1))
        self.assertEqual(PUBLISHER.FEED_URL, "https://k2unlocked.org/apk")
        self.assertEqual(PUBLISHER.repository_url("alpha", "0"), "https://dev.k2unlocked.org/alpha/v0/armv7/Packages.adb")
        self.assertEqual(PUBLISHER.repository_url("beta", "0"), "https://dev.k2unlocked.org/beta/v0/armv7/Packages.adb")
        self.assertEqual(PUBLISHER.repository_url("stable", "0"), "https://k2unlocked.org/apk/v0/armv7/Packages.adb")
        releases = [{"tag_name": "platform-0.1.0-alpha.1-feed-1", "draft": False}]
        self.assertEqual(PUBLISHER.select_candidates(releases, {})["0"], releases[0])

    def test_scoped_testing_urls_and_frozen_legacy_paths_stage_together(self):
        for channel in ('alpha', 'beta'):
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                version = f'2.0.1-{channel}.1'
                active = {'release_tag': f'platform-{version}-feed-4', 'sha256': 'a' * 64,
                          'repository_scope': 'platform'}
                old = {'release_tag': f'platform-2.0.0-{channel}.1-feed-3', 'sha256': 'b' * 64}
                publication = {'channels': {}, 'signing_key_sha256': PUBLISHER.digest(PUBLISHER.PUBLIC_KEY),
                               'prerelease_channels': {channel: {'2': active}},
                               'prerelease_archives': {channel: {'v2': old}}}
                registry = root / 'registry.json'
                registry.write_text(json.dumps(dict(publication, schema_version=1)))
                with patch.object(PUBLISHER, 'stage_repository') as stage:
                    PUBLISHER.stage(registry, root, channel=channel)
                self.assertEqual({call.args[1].relative_to(root).as_posix() for call in stage.call_args_list},
                                 {f'{channel}/v2', f'{channel}/v{version}'})
                self.assertEqual(PUBLISHER.repository_url(channel, '2', platform_version=version),
                                 f'https://dev.k2unlocked.org/{channel}/v{version}/armv7/Packages.adb')
                publication['prerelease_archives'][channel] = {'v3': old}
                with self.assertRaisesRegex(ValueError, 'Archived feed path'):
                    PUBLISHER.publication_entries(publication, channel)

    def test_retention_counts_distinct_paths_and_blocks_excess_protected_feeds(self):
        def entry(number):
            return {'release_tag': f'platform-2.0.0-beta.{number}-feed-{number}',
                    'sha256': 'a' * 64, 'repository_scope': 'platform'}
        active = entry(6)
        registry = {'channels': {'2': {'release_tag': 'platform-2.0.0-feed-1', 'sha256': 'b' * 64}},
                    'prerelease_channels': {'beta': {'2': active}},
                    'prerelease_archives': {'beta': {
                        **{f'v2.0.0-beta.{n}': entry(n) for n in range(1, 6)},
                        'v2.0.0-beta.6': dict(active),
                    }}}
        stable = dict(registry['channels'])
        PUBLISHER.trim_testing_archives(registry, 'beta')
        self.assertEqual(set(PUBLISHER.publication_entries(registry, 'beta')),
                         {f'v2.0.0-beta.{n}' for n in range(2, 7)})
        self.assertNotIn('v2.0.0-beta.6', registry['prerelease_archives']['beta'])
        self.assertEqual(registry['channels'], stable)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = root / 'registry.json'
            config.write_text(json.dumps({**registry, 'schema_version': 1,
                                          'signing_key_sha256': PUBLISHER.digest(PUBLISHER.PUBLIC_KEY)}))
            with patch.object(PUBLISHER, 'stage_repository') as stage:
                PUBLISHER.stage(config, root, channel='beta')
            self.assertEqual({call.args[1].relative_to(root).as_posix() for call in stage.call_args_list},
                             {f'beta/v2.0.0-beta.{n}' for n in range(2, 7)})
            self.assertFalse((root / 'apk').exists())
        for archive in registry['prerelease_archives']['beta'].values():
            archive['retain_for_migration'] = True
        registry['prerelease_archives']['beta']['v2.0.0-beta.1'] = {
            **entry(1), 'retain_for_migration': True}
        with self.assertRaisesRegex(ValueError, 'more than 5 current or migration feeds'):
            PUBLISHER.trim_testing_archives(registry, 'beta')
        self.assertEqual(len(registry['prerelease_archives']['beta']), 5)
        PUBLISHER.trim_testing_archives(registry, 'stable')
        self.assertEqual(registry['channels'], stable)

    def test_migration_retention_marker_must_be_boolean(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / 'registry.json'
            entry = {'release_tag': 'platform-2.0.0-alpha.1-feed-1',
                     'sha256': 'a' * 64, 'retain_for_migration': 'true'}
            publication = {'schema_version': 1, 'channels': {},
                           'signing_key_sha256': PUBLISHER.digest(PUBLISHER.PUBLIC_KEY),
                           'prerelease_channels': {'alpha': {'2': entry}}}
            registry.write_text(json.dumps(publication))
            with self.assertRaisesRegex(ValueError, 'migration retention flag'):
                PUBLISHER.load_registry(registry)
            entry['retain_for_migration'] = True
            registry.write_text(json.dumps(publication))
            self.assertEqual(PUBLISHER.load_registry(registry), publication)

    def test_scoped_feed_cannot_be_served_at_a_shared_url_or_claim_extra_platforms(self):
        entry = {'release_tag': 'platform-2.0.1-beta.1-feed-4', 'repository_scope': 'platform'}
        manifest = {'repository_scope': 'platform', 'platform_version': '2.0.1-beta.1',
                    'platform_rootfs_sha256': 'a' * 64, 'compatible_platforms': {'2.0.1-beta.1': 'a' * 64}}
        PUBLISHER.validate_repository_scope(manifest, entry, 'beta')
        with self.assertRaisesRegex(ValueError, 'repository scope'):
            PUBLISHER.validate_repository_scope(manifest, {'release_tag': entry['release_tag']}, 'beta')
        with self.assertRaisesRegex(ValueError, 'repository scope'):
            PUBLISHER.validate_repository_scope(manifest, entry, 'stable')
        manifest['compatible_platforms']['2.0.0-beta.1'] = 'b' * 64
        with self.assertRaisesRegex(ValueError, 'exact supported rootfs'):
            PUBLISHER.validate_repository_scope(manifest, entry, 'beta')

    def test_empty_registry_preserves_key_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "registry.json"
            registry.write_text(json.dumps({"schema_version": 1,
                "signing_key_sha256": PUBLISHER.digest(PUBLISHER.PUBLIC_KEY), "channels": {}}))
            PUBLISHER.stage(registry, root)
            self.assertFalse((root / "apk").exists())

    def test_only_active_registry_matching_candidate_uses_staged_inputs(self):
        tag = "platform-0.1.0-alpha.1-feed-1"
        checksum = "a" * 64
        candidate = {"channel": "alpha", "feed": {"release_tag": tag, "bundle_sha256": checksum},
                     "prepared_inputs": {"artifact_id": 123},
                     "orchestration": {"request_id": 7, "workflow_commit": "b" * 40}}
        publication = {"channels": {}, "prerelease_channels": {"alpha": {"0": {"release_tag": tag, "sha256": checksum}}}}
        self.assertTrue(PUBLISHER.pending_candidate(candidate, publication, lambda _: "b" * 40))
        self.assertFalse(PUBLISHER.pending_candidate(candidate, publication, lambda _: None))
        self.assertFalse(PUBLISHER.pending_candidate(candidate, {"channels": {}}, lambda _: "b" * 40))
        self.assertFalse(PUBLISHER.pending_candidate(None, publication, lambda _: "b" * 40))
        self.assertFalse(PUBLISHER.pending_candidate({"feed": candidate["feed"]}, publication, lambda _: "b" * 40))
        with self.assertRaisesRegex(ValueError, "reference differs"):
            PUBLISHER.pending_candidate(candidate, publication, lambda _: "c" * 40)

    def test_reviewed_candidate_uses_exact_local_bundle_and_validates_other_channels(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundle = root / "candidate.tar.gz"
            bundle.write_bytes(b"candidate")
            checksum = PUBLISHER.digest(bundle)
            registry = root / "registry.json"
            registry.write_text(json.dumps({"schema_version": 1,
                "signing_key_sha256": PUBLISHER.digest(PUBLISHER.PUBLIC_KEY), "channels": {
                    "0": {"release_tag": "platform-0.1.0-alpha.1-feed-1", "sha256": checksum},
                    "1": {"release_tag": "platform-1.2.3-feed-2", "sha256": "a" * 64}}}))
            with patch.object(PUBLISHER, "run") as download, \
                    patch.object(PUBLISHER, "unpack", return_value={}) as unpack, \
                    patch.object(PUBLISHER, "verify_signatures") as signatures:
                PUBLISHER.stage(registry, root, candidate_bundle=bundle)
            self.assertEqual(unpack.call_args_list[0].args[0], bundle)
            self.assertEqual(unpack.call_args_list[0].args[3], checksum)
            self.assertEqual(signatures.call_count, 2)
            download.assert_called_once()
            self.assertIn("platform-1.2.3-feed-2", download.call_args.args)

    def test_testing_site_stages_only_the_selected_channel(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "registry.json"
            registry.write_text(json.dumps({"schema_version": 1,
                "signing_key_sha256": PUBLISHER.digest(PUBLISHER.PUBLIC_KEY),
                "channels": {"0": {"release_tag": "platform-0.1.0-feed-3", "sha256": "c" * 64}},
                "prerelease_channels": {"alpha": {"0": {"release_tag": "platform-0.1.0-alpha.1-feed-1", "sha256": "a" * 64}},
                                        "beta": {"0": {"release_tag": "platform-0.1.0-beta.1-feed-2", "sha256": "b" * 64}}}}))
            with patch.object(PUBLISHER, "run") as download, \
                    patch.object(PUBLISHER, "unpack", return_value={"candidate_channel": "alpha"}), \
                    patch.object(PUBLISHER, "verify_signatures"):
                PUBLISHER.stage(registry, root, channel="alpha")
            self.assertTrue((root / "alpha").is_dir())
            self.assertFalse((root / "apk").exists())
            self.assertFalse((root / "beta").exists())
            download.assert_called_once()
            self.assertIn("platform-0.1.0-alpha.1-feed-1", download.call_args.args)
            with patch.object(PUBLISHER, "run"), \
                    patch.object(PUBLISHER, "unpack", return_value={"candidate_channel": "alpha"}), \
                    self.assertRaisesRegex(ValueError, "does not belong"):
                PUBLISHER.stage(registry, root, channel="stable")

    def test_unreviewed_candidate_bundle_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundle = root / "candidate.tar.gz"
            bundle.write_bytes(b"unknown")
            registry = root / "registry.json"
            registry.write_text(json.dumps({"schema_version": 1,
                "signing_key_sha256": PUBLISHER.digest(PUBLISHER.PUBLIC_KEY), "channels": {
                    "0": {"release_tag": "platform-0.1.0-alpha.1-feed-1", "sha256": "a" * 64}}}))
            with patch.object(PUBLISHER, "run") as download, self.assertRaisesRegex(ValueError, "exactly one"):
                PUBLISHER.stage(registry, root, candidate_bundle=bundle)
            download.assert_not_called()

    def test_newest_snapshot_is_per_major_and_drafts_are_ignored(self):
        releases = [{"tag_name": tag, "draft": draft} for tag, draft in (
            ("platform-1.0.0-feed-9", False), ("platform-1.1.0-feed-10", False),
            ("platform-1.1.0-feed-11", True), ("platform-2.0.0-feed-1", False),
            ("v4.0.0", False),
        )]
        selected = PUBLISHER.select_candidates(releases, {
            "1": {"release_tag": "platform-1.0.0-feed-9"},
            "3": {"release_tag": "platform-3.0.0-feed-1"},
        })
        self.assertEqual({major: release["tag_name"] for major, release in selected.items()}, {
            "1": "platform-1.1.0-feed-10", "2": "platform-2.0.0-feed-1",
        })

    @unittest.skipUnless(os.environ.get("K2_TEST_APK_TRANSACTION"), "requires Docker")
    def test_signed_apk_install_preserves_base_inventory_and_world(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "candidate"
            (folder / "armv7").mkdir(parents=True)
            (folder / "keys").mkdir()
            key = root / "fixture.pem"
            public = folder / "keys/k2-unlocked.rsa.pub"
            subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-out", str(key),
                            "-pkeyopt", "rsa_keygen_bits:2048"],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            PUBLISHER.run("openssl", "pkey", "-in", str(key), "-pubout", "-out", str(public))
            PUBLISHER.run("docker", "pull", "alpine:3.24.4")
            image = PUBLISHER.run("docker", "image", "inspect", "--format",
                                  "{{index .RepoDigests 0}}", "alpine:3.24.4")
            PUBLISHER.run("docker", "run", "--rm", "--network", "none",
                          "-v", f"{root}:/work", image, "sh", "-ec", """
                mkdir -p /tmp/root /tmp/base/usr/share/k2-test
                echo base >/tmp/base/usr/share/k2-test/base
                apk mkpkg --compat 3.0.0 --info name:fixture-base --info version:1.0.0-r0 \
                    --info arch:noarch --files /tmp/base --output /tmp/base.apk
                apk --root /tmp/root --arch armv7 --initdb --repositories-file /dev/null \
                    --no-network --allow-untrusted add --no-scripts /tmp/base.apk
                tar -C /tmp/root -cpf /work/platform.tar .
                for name in "$@"; do
                    mkdir -p /tmp/payload/usr/share/k2-test
                    echo "$name" >"/tmp/payload/usr/share/k2-test/$name"
                    apk mkpkg --compat 3.0.0 --info "name:$name" --info version:1.0.0-r0 \
                        --info arch:noarch --files /tmp/payload --sign-key /work/fixture.pem \
                        --output "/work/candidate/armv7/$name-1.0.0-r0.apk"
                    rm -rf /tmp/payload
                done
                apk mkndx --sign-key /work/fixture.pem --keys-dir /work/candidate/keys \
                    --output /work/candidate/armv7/Packages.adb /work/candidate/armv7/*.apk
            """, "fixture", *sorted(PUBLISHER.EXPECTED_PACKAGES))
            platform = root / "platform.tar"
            manifest = {
                "schema_version": 1, "platform_version": "1.0.0", "architecture": "armv7",
                "signed": True, "builder_image": image,
                "platform_rootfs_sha256": PUBLISHER.digest(platform),
                "signing_key_sha256": PUBLISHER.digest(public),
                "index_sha256": PUBLISHER.digest(folder / "armv7/Packages.adb"),
                "packages": {},
            }
            for name in PUBLISHER.EXPECTED_PACKAGES:
                asset = f"{name}-1.0.0-r0.apk"
                manifest["packages"][name] = {"asset": asset, "version": "1.0.0-r0",
                                              "sha256": PUBLISHER.digest(folder / "armv7" / asset)}
            (folder / "manifest.json").write_text(json.dumps(manifest))
            bundle = root / "feed.tar.gz"
            with tarfile.open(bundle, "w:gz") as archive:
                for path in folder.iterdir():
                    archive.add(path, arcname=path.name)
            registry = root / "registry.json"
            registry.write_text(json.dumps({"schema_version": 1, "signing_key_sha256": PUBLISHER.digest(public),
                "channels": {"1": {"release_tag": "platform-1.0.0-feed-1", "sha256": PUBLISHER.digest(bundle)}},
                "prerelease_channels": {"beta": {"1": {"release_tag": "platform-1.0.0-beta.1-feed-2", "sha256": "a" * 64}}}}))
            scratch = root / "scratch"
            scratch.mkdir()
            installed = root / "installed.tar"
            with patch.object(PUBLISHER, "REGISTRY", registry), patch.object(PUBLISHER, "PUBLIC_KEY", public):
                _, repository, _ = PUBLISHER.install(platform, bundle, installed, scratch)
            self.assertEqual(repository, "https://k2unlocked.org/apk/v1/armv7/Packages.adb")
            with tarfile.open(installed) as archive:
                files = {name.lstrip("./"): name for name in archive.getnames()}
                world = archive.extractfile(files["etc/apk/world"]).read().decode()
                for name in PUBLISHER.EXPECTED_PACKAGES:
                    self.assertIn(name, world.splitlines())
                self.assertIn("fixture-base", world)
                self.assertEqual(archive.extractfile(files["etc/apk/k2-unlocked.repositories"]).read(),
                                 (repository + "\n").encode())
                self.assertIn("lib/apk/db/installed", files)
                self.assertEqual(archive.extractfile(files["etc/apk/keys/k2-unlocked.rsa.pub"]).read(),
                                 public.read_bytes())

            for channel in ('alpha', 'beta'):
                with self.subTest(channel=channel):
                    legacy_manifest = dict(manifest, schema_version=1, candidate_channel=channel)
                    legacy_manifest.pop('repository_scope', None)
                    (folder / 'manifest.json').write_text(json.dumps(legacy_manifest))
                    legacy_bundle = root / f'{channel}-legacy.tar.gz'
                    with tarfile.open(legacy_bundle, 'w:gz') as archive:
                        for path in folder.iterdir():
                            archive.add(path, arcname=path.name)
                    legacy_entry = {'release_tag': 'platform-1.0.0-feed-1',
                                    'sha256': PUBLISHER.digest(legacy_bundle)}
                    manifest.update(schema_version=2, candidate_channel=channel, repository_scope='platform',
                                    compatible_platforms={'1.0.0': PUBLISHER.digest(platform)})
                    (folder / 'manifest.json').write_text(json.dumps(manifest))
                    with tarfile.open(bundle, 'w:gz') as archive:
                        for path in folder.iterdir():
                            archive.add(path, arcname=path.name)
                    entry = {'release_tag': 'platform-1.0.0-feed-2', 'sha256': PUBLISHER.digest(bundle),
                             'repository_scope': 'platform'}
                    registry.write_text(json.dumps({'schema_version': 1,
                        'signing_key_sha256': PUBLISHER.digest(public), 'channels': {},
                        'prerelease_channels': {channel: {'1': entry}},
                        'prerelease_archives': {channel: {'v1': legacy_entry}}}))
                    scratch = root / channel
                    scratch.mkdir()
                    site = scratch / 'site'
                    site.mkdir()
                    with patch.object(PUBLISHER, 'REGISTRY', registry), patch.object(PUBLISHER, 'PUBLIC_KEY', public):
                        _, repository, _ = PUBLISHER.install(platform, bundle, scratch / 'installed.tar', scratch)
                        PUBLISHER.stage(registry, site, channel=channel, candidate_bundles={
                            entry['sha256']: bundle, legacy_entry['sha256']: legacy_bundle})
                    expected = f'https://dev.k2unlocked.org/{channel}/v1.0.0/armv7/Packages.adb'
                    self.assertEqual(repository, expected)
                    with tarfile.open(scratch / 'installed.tar') as archive:
                        files = {name.lstrip('./'): name for name in archive.getnames()}
                        self.assertEqual(archive.extractfile(files['etc/apk/k2-unlocked.repositories']).read(),
                                         (expected + '\n').encode())
                        world = archive.extractfile(files['etc/apk/world']).read().decode()
                        self.assertIn('fixture-base', world)
                    self.assertEqual((site / channel / 'v1/armv7/Packages.adb').read_bytes(),
                                     (folder / 'armv7/Packages.adb').read_bytes())
                    self.assertEqual((site / channel / 'v1.0.0/armv7/Packages.adb').read_bytes(),
                                     (folder / 'armv7/Packages.adb').read_bytes())
