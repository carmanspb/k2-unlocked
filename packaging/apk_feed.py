"""Verify and stage approved signed Platform APK repository bundles for GitHub Pages."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

FEED_REPOSITORY = "carmanspb/k2-unlocked-package-feed"
ARCH = "armv7"
REGISTRY = Path(__file__).resolve().parents[1] / "config/apk-feeds.json"
PUBLIC_KEY = REGISTRY.with_name("k2-unlocked.rsa.pub")
FEED_URL = "https://k2unlocked.org/apk"
DEVELOPMENT_FEED_URL = "https://dev.k2unlocked.org"
RELEASE_CHANNELS = ("stable", "beta", "alpha")
TESTING_FEED_RETENTION = 5
VERSION = re.compile(r"\d+\.\d+\.\d+(?:-(?:alpha|beta|pre|rc)\.?\d*)?")
HASH = re.compile(r"[0-9a-f]{64}")
TAG = re.compile(rf"platform-({VERSION.pattern})-feed-([1-9][0-9]*)")

BED_DEBRIS_MODEL = "k2-print-watch-model-bed-debris"
FAILED_PRINT_MODEL = "k2-print-watch-model-failed-print"
HARDWARE_BUS_PACKAGES = {"k2-unlocked-hardware-bus", "k2-hardware-bus"}

EXPECTED_PACKAGES = {
    "k2-application-settings", "k2-boot-cleanup", "k2-bootsplash", "k2-data-layout",
    "k2-network", "k2-system", "k2-print-watch", "k2-unlocked-ngnix-config", "k2-unlocked-fluidd", "k2-unlocked-mainsail",
    "k2-unlocked-klipper", "k2-unlocked-moonraker", "k2-unlocked-touchscreen",
    "k2-unlocked-camera", "k2-unlocked-creality-bridge", "k2-unlocked-config",
}

def valid_inventory(packages):
    # Historical feeds remain readable; a native transport and its service
    # definition must arrive together, never as an incomplete pair.
    packages = set(packages) - {"k2-timelapse"}
    bus = packages & HARDWARE_BUS_PACKAGES
    if bus and bus != HARDWARE_BUS_PACKAGES:
        return False
    return packages - HARDWARE_BUS_PACKAGES in (
        EXPECTED_PACKAGES, EXPECTED_PACKAGES | {BED_DEBRIS_MODEL},
        EXPECTED_PACKAGES | {BED_DEBRIS_MODEL, FAILED_PRINT_MODEL})



def parse_tag(tag):
    match = TAG.fullmatch(tag)
    if not match or not VERSION.fullmatch(match[1]):
        raise ValueError(f"Invalid feed release tag: {tag}")
    return match[1].split(".", 1)[0], match[1], int(match[2])


def channel_entries(publication, channel):
    if channel not in RELEASE_CHANNELS:
        raise ValueError("Unknown APK release channel")
    if channel == "stable":
        return publication["channels"]
    return publication.get("prerelease_channels", {}).get(channel, {})


def repository_url(channel, major, *, platform_version=None):
    if channel not in RELEASE_CHANNELS or not re.fullmatch(r"[0-9]+", str(major)):
        raise ValueError("Invalid APK release channel or Platform major")
    base = FEED_URL if channel == "stable" else f"{DEVELOPMENT_FEED_URL}/{channel}"
    version = str(major)
    if platform_version is not None:
        if (channel == 'stable' or not VERSION.fullmatch(platform_version)
                or platform_version.split('.', 1)[0] != str(major)):
            raise ValueError('Invalid testing Platform repository version')
        version = platform_version
    return f"{base}/v{version}/{ARCH}/Packages.adb"


def repository_path(channel, entry):
    major, version, _ = parse_tag(entry['release_tag'])
    scope = entry.get('repository_scope', 'major')
    if scope not in {'major', 'platform'} or (scope == 'platform' and channel == 'stable'):
        raise ValueError('Invalid feed repository scope')
    return 'v' + (version if scope == 'platform' else major)


def publication_entries(publication, channel):
    """Keep frozen testing URLs alongside the current feed for each major."""
    archived = publication.get('prerelease_archives', {}).get(channel, {})
    entries = dict(archived) if channel != 'stable' else {}
    for path, entry in entries.items():
        if path != repository_path(channel, entry):
            raise ValueError('Archived feed path differs from its approved identity')
    for entry in channel_entries(publication, channel).values():
        path = repository_path(channel, entry)
        if path in entries and entries[path] != entry:
            raise ValueError('Current feed would overwrite a frozen repository')
        entries[path] = entry
    return entries


def feed_recency(item):
    """Order distinct testing repository paths by Platform and feed version."""
    path, entry = item
    _, version, number = parse_tag(entry['release_tag'])
    base, separator, suffix = version.partition('-')
    rank, ordinal = 4, 0
    if separator:
        qualifier = re.fullmatch(r'(alpha|beta|pre|rc)\.?(\d*)', suffix)
        rank = ('alpha', 'beta', 'pre', 'rc').index(qualifier[1])
        ordinal = int(qualifier[2] or 0)
    return (*map(int, base.split('.')), rank, ordinal, number, path)


def trim_testing_archives(publication, channel):
    """Keep current and explicitly protected paths before retaining newer archives."""
    if channel not in ('alpha', 'beta'):
        return
    entries = publication_entries(publication, channel)
    current = {repository_path(channel, entry)
               for entry in channel_entries(publication, channel).values()}
    protected = current | {path for path, entry in entries.items()
                           if entry.get('retain_for_migration') is True}
    if len(protected) > TESTING_FEED_RETENTION:
        raise ValueError(f'{channel} has more than {TESTING_FEED_RETENTION} current or migration feeds; '
                         'Review retention before retiring any protected feed')
    archives = publication.get('prerelease_archives', {}).get(channel, {})
    room = TESTING_FEED_RETENTION - len(protected)
    candidates = sorted(((path, entry) for path, entry in archives.items()
                         if path not in protected), key=feed_recency, reverse=True)
    retained = protected | {path for path, _ in candidates[:room]}
    for path in list(archives):
        if path in current or path not in retained:
            del archives[path]


def validate_repository_scope(manifest, entry, channel):
    if manifest.get('repository_scope', 'major') != entry.get('repository_scope', 'major'):
        raise ValueError('Signed feed repository scope differs from the approved registry')
    repository_path(channel, entry)
    if manifest.get('repository_scope') == 'platform':
        expected = {manifest['platform_version']: manifest['platform_rootfs_sha256']}
        if manifest.get('compatible_platforms') != expected:
            raise ValueError('Platform-scoped feed must identify its exact supported rootfs')


def load_registry(path=None, key=None):
    path = path or REGISTRY
    key = key or PUBLIC_KEY
    publication = json.loads(path.read_text())
    if (publication["schema_version"] != 1
            or publication["signing_key_sha256"] != digest(key)):
        raise ValueError("Registry must pin the approved public signing key")
    if set(publication.get("prerelease_channels", {})) - {"alpha", "beta"}:
        raise ValueError("Invalid prerelease feed channels")
    if set(publication.get('prerelease_archives', {})) - {'alpha', 'beta'}:
        raise ValueError('Invalid archived testing channels')
    for channel in RELEASE_CHANNELS:
        for major, entry in channel_entries(publication, channel).items():
            if parse_tag(entry["release_tag"])[0] != major or not HASH.fullmatch(entry["sha256"]):
                raise ValueError(f"Invalid {channel} feed registry entry for Platform v{major}")
        for entry in publication_entries(publication, channel).values():
            if not HASH.fullmatch(entry.get('sha256', '')):
                raise ValueError('Invalid archived feed checksum')
            if (channel != 'stable' and 'retain_for_migration' in entry and
                    type(entry['retain_for_migration']) is not bool):
                raise ValueError('Invalid testing feed migration retention flag')
    return publication


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(bundle, folder, expected_platform, expected_hash):
    if not HASH.fullmatch(expected_hash) or digest(bundle) != expected_hash:
        raise ValueError("Feed bundle checksum does not match the approved publication manifest")
    folder.mkdir()
    with tarfile.open(bundle) as archive:
        seen = set()
        for member in archive.getmembers():
            name = Path(member.name)
            if str(name) in seen:
                raise ValueError(f"Duplicate feed bundle member: {member.name}")
            seen.add(str(name))
            if member.isdir() and str(name) in {ARCH, "keys"}:
                continue
            if (not member.isfile() or name.is_absolute() or ".." in name.parts
                    or (str(name) not in {"manifest.json", "keys/k2-unlocked.rsa.pub"} and
                        (len(name.parts) != 2 or name.parts[0] != ARCH
                         or not (name.name.endswith(".apk") or name.name == "Packages.adb")))):
                raise ValueError(f"Unexpected APK bundle path: {member.name}")
        archive.extractall(folder, filter="data")
    manifest = json.loads((folder / "manifest.json").read_text())
    scoped = manifest.get('repository_scope') == 'platform'
    if (manifest['schema_version'] != (2 if scoped else 1)
            or (scoped and manifest.get('candidate_channel') not in {'alpha', 'beta'})
            or manifest["platform_version"] != expected_platform
            or manifest["architecture"] != ARCH or manifest.get("test_only")
            or not manifest.get("signed")):
        raise ValueError("Expected a signed production bundle for the approved Platform version")
    if digest(folder / "keys/k2-unlocked.rsa.pub") != manifest["signing_key_sha256"]:
        raise ValueError("Feed public key checksum mismatch")
    expected = {"Packages.adb": manifest["index_sha256"]}
    for package in manifest["packages"].values():
        asset = package["asset"]
        if Path(asset).name != asset or not asset.endswith(".apk") or asset in expected:
            raise ValueError(f"Invalid package asset: {asset}")
        expected[asset] = package["sha256"]
    if not manifest["packages"] or {item.name for item in (folder / ARCH).iterdir()} != set(expected):
        raise ValueError("Bundle package inventory does not match its manifest")
    for asset, sha256 in expected.items():
        if not HASH.fullmatch(sha256) or digest(folder / ARCH / asset) != sha256:
            raise ValueError(f"Feed artifact checksum mismatch: {asset}")
    return manifest


def local_builder_image(image):
    pinned = re.fullmatch(r"(?:docker.io/library/)?alpine@(sha256:[0-9a-f]{64})", image)
    if not pinned:
        raise ValueError("Invalid pinned Alpine builder image")
    mirror = f"mirror.gcr.io/library/alpine@{pinned[1]}"
    for reference in (image, mirror):
        local = subprocess.run(("docker", "image", "inspect", reference),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if local.returncode == 0:
            return reference
    try:
        run("docker", "pull", image)
    except subprocess.CalledProcessError:
        print(f"Alpine pull failed. Trying the same digest at {mirror}", flush=True)
        run("docker", "pull", mirror)
        return mirror
    return image


def verify_signatures(folder, manifest, trusted_key_sha256):
    if manifest["signing_key_sha256"] != trusted_key_sha256:
        raise ValueError("Feed signing key does not match the approved public key")
    image = local_builder_image(manifest["builder_image"])
    prefix = ("docker", "run", "--rm", "--pull=never", "--network", "none",
              "-v", f"{folder}:/feed:ro", image,
              "apk", "--keys-dir", "/feed/keys", "verify")
    for package in sorted((folder / ARCH).glob("*.apk")):
        run(*prefix, f"/feed/{ARCH}/{package.name}")
    run(*prefix, f"/feed/{ARCH}/Packages.adb")
    return image


def select_candidates(releases, channels):
    newest = {}
    for release in releases:
        tag = release["tag_name"]
        if release["draft"] or not TAG.fullmatch(tag):
            continue
        major, _, number = parse_tag(tag)
        if major in channels and number <= parse_tag(channels[major]["release_tag"])[2]:
            continue
        if major not in newest or number > parse_tag(newest[major]["tag_name"])[2]:
            newest[major] = release
    return newest


def propose(registry):
    publication = load_registry(registry)
    channels = publication["channels"]
    releases = [json.loads(line) for line in run(
        "gh", "api", "--paginate", f"repos/{FEED_REPOSITORY}/releases",
        "--jq", ".[] | @json").splitlines()]
    candidates = select_candidates([release for release in releases if TAG.fullmatch(release.get("tag_name", ""))
                                    and not release.get("prerelease") and "-" not in parse_tag(release["tag_name"])[1]], channels)
    if not candidates:
        return
    with tempfile.TemporaryDirectory() as temp:
        for major, release in sorted(candidates.items()):
            tag = release["tag_name"]
            _, platform, _ = parse_tag(tag)
            directory = Path(temp) / major
            directory.mkdir()
            run("gh", "release", "download", tag, "--repo", FEED_REPOSITORY,
                "--pattern", "apk-feed.tar.gz", "--dir", str(directory))
            bundle = directory / "apk-feed.tar.gz"
            sha = digest(bundle)
            manifest = unpack(bundle, directory / "verified", platform, sha)
            verify_signatures(directory / "verified", manifest, publication["signing_key_sha256"])
            if not valid_inventory(manifest["packages"]):
                raise ValueError(f"Candidate {tag} does not include all firmware packages")
            channels[major] = {"release_tag": tag, "sha256": sha}
    registry.write_text(json.dumps(publication, indent=2, sort_keys=True) + "\n")


def pending_candidate(candidate, publication, lookup):
    """Use staged inputs only for the active candidate matching the reviewed registry."""
    if not candidate or 'orchestration' not in candidate or 'prepared_inputs' not in candidate:
        return False
    feed = candidate['feed']
    major, _, _ = parse_tag(feed['release_tag'])
    entry = channel_entries(publication, candidate['channel']).get(major, {})
    if entry.get('release_tag') != feed['release_tag'] or entry.get('sha256') != feed['bundle_sha256']:
        return False
    from release_candidate_identity import request_active
    return request_active(candidate, lookup)


def stage_repository(entry, folder, channel, trusted_key, bundle=None):
    tag = entry['release_tag']
    _, platform, _ = parse_tag(tag)
    with tempfile.TemporaryDirectory() as directory:
        if bundle is None:
            run('gh', 'release', 'download', tag, '--repo', FEED_REPOSITORY,
                '--pattern', 'apk-feed.tar.gz', '--dir', directory)
            bundle = Path(directory) / 'apk-feed.tar.gz'
        manifest = unpack(bundle, folder, platform, entry['sha256'])
        if manifest.get('candidate_channel', 'stable') != channel:
            raise ValueError(f'Signed feed does not belong to {channel}')
        validate_repository_scope(manifest, entry, channel)
        verify_signatures(folder, manifest, trusted_key)
    print(f'Staged verified {channel}/{folder.name} from {tag}', flush=True)


def stage(registry, site, *, candidate_bundle=None, candidate_bundles=None, channel="stable"):
    publication = load_registry(registry)
    entries = publication_entries(publication, channel)
    bundles = dict(candidate_bundles or {})
    if candidate_bundle is not None:
        bundles[digest(candidate_bundle)] = candidate_bundle
    for checksum, bundle in bundles.items():
        if digest(bundle) != checksum or sum(entry['sha256'] == checksum for entry in entries.values()) != 1:
            raise ValueError('Candidate bundle must match exactly one reviewed registry entry')
    if not entries:
        return
    apk_root = site / ('apk' if channel == 'stable' else channel)
    apk_root.mkdir()
    keys = apk_root / 'keys'
    keys.mkdir()
    for path, entry in sorted(entries.items()):
        stage_repository(entry, apk_root / path, channel, publication['signing_key_sha256'],
                         bundles.get(entry['sha256']))
    shutil.copyfile(PUBLIC_KEY, keys / 'k2-unlocked.rsa.pub')


def approved_installation(platform_tar, bundle, scratch):
    publication = load_registry()
    bundle_hash = digest(bundle)
    matches = [(channel, major, entry) for channel in RELEASE_CHANNELS
               for major, entry in channel_entries(publication, channel).items()
               if entry["sha256"] == bundle_hash]
    if len(matches) != 1:
        raise ValueError("Firmware must use a feed approved in config/apk-feeds.json")
    channel, major, approved = matches[0]
    _, platform, _ = parse_tag(approved["release_tag"])
    folder = scratch / "approved-feed"
    manifest = unpack(bundle, folder, platform, approved["sha256"])
    if manifest.get("candidate_channel", "stable") != channel:
        raise ValueError("Signed feed channel differs from the approved registry")
    validate_repository_scope(manifest, approved, channel)
    image = verify_signatures(folder, manifest, publication["signing_key_sha256"])
    actual_base_hash = digest(platform_tar)
    compatible = manifest.get("compatible_platforms", {
        manifest["platform_version"]: manifest["platform_rootfs_sha256"]
    })
    if actual_base_hash not in compatible.values():
        raise ValueError("Feed was not validated against the selected Platform rootfs")
    if not valid_inventory(manifest["packages"]):
        raise ValueError("Approved feed lacks the complete firmware package inventory")
    repository = repository_url(channel, major, platform_version=(
        manifest['platform_version'] if manifest.get('repository_scope') == 'platform' else None))
    return manifest, folder, approved, image, repository


def install(platform_tar, bundle, destination, scratch):
    """Install approved packages using native host APK, without target service scripts."""
    manifest, folder, approved, image, repository = approved_installation(platform_tar, bundle, scratch)
    expected = scratch / "expected.txt"
    expected.write_text("".join(f"{name}-{entry['version']}\n"
                                for name, entry in sorted(manifest["packages"].items())))
    recipe = (
        "docker", "run", "--rm", "--pull=never", "--network", "none",
        "-e", f"K2_REPOSITORY={repository}",
        "-v", f"{platform_tar.resolve()}:/platform.tar:ro",
        "-v", f"{folder}:/feed:ro", "-v", f"{scratch}:/output",
        image, "sh", "-ec",
        """
        mkdir /target
        tar -xpf /platform.tar -C /target
        apk --root /target --arch armv7 --repositories-file /dev/null list --installed > /tmp/before
        apk --root /target --arch armv7 --repositories-file /dev/null \
            --repository /feed/armv7/Packages.adb --keys-dir /feed/keys \
            --no-network --no-scripts add "$@"
        apk --root /target --arch armv7 --repositories-file /dev/null list --installed > /tmp/after
        while IFS= read -r line; do
            grep -Fxq "$line" /tmp/after || { echo "Base package changed: $line"; exit 1; }
        done < /tmp/before
        cut -d' ' -f1 /tmp/before | sort >/tmp/before-names
        cut -d' ' -f1 /tmp/after | sort >/tmp/after-names
        comm -13 /tmp/before-names /tmp/after-names >/tmp/new
        diff /output/expected.txt /tmp/new
        test -s /target/lib/apk/db/installed
        mkdir -p /target/etc/apk/keys /target/etc/k2-unlocked
        cp /feed/keys/k2-unlocked.rsa.pub /target/etc/apk/keys/
        printf '%s\n' "$K2_REPOSITORY" >/target/etc/apk/k2-unlocked.repositories
        rm -f /target/var/log/apk.log
        tar -C /target -cpf /output/installed-platform.tar .
        """,
        "install", *sorted(manifest["packages"]),
    )
    run(*recipe)
    (scratch / "installed-platform.tar").rename(destination)
    return manifest, repository, approved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--site", type=Path)
    mode.add_argument("--propose", action="store_true")
    parser.add_argument("--channel", choices=RELEASE_CHANNELS, default="stable")
    parser.add_argument("--candidate-bundle", type=Path, help="Verify a locally staged candidate feed against its registry pin")
    args = parser.parse_args()
    if args.propose:
        propose(args.registry)
    else:
        stage(args.registry, args.site, candidate_bundle=args.candidate_bundle, channel=args.channel)
