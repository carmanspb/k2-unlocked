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
NOTES = "release-notes.json"
REGISTRY = Path(__file__).resolve().parents[1] / "config/apk-feeds.json"
PUBLIC_KEY = REGISTRY.with_name("k2-unlocked.rsa.pub")
FEED_URL = "https://k2unlocked.org/apk"
DEVELOPMENT_FEED_URL = "https://dev.k2unlocked.org"
RELEASE_CHANNELS = ("stable", "beta", "alpha")
VERSION = re.compile(r"\d+\.\d+\.\d+(?:-(?:alpha|beta|pre|rc)\.?\d*)?")
HASH = re.compile(r"[0-9a-f]{64}")
TAG = re.compile(rf"platform-({VERSION.pattern})-feed-([1-9][0-9]*)")

BED_DEBRIS_MODEL = "k2-print-watch-model-bed-debris"
FAILED_PRINT_MODEL = "k2-print-watch-model-failed-print"

EXPECTED_PACKAGES = {
    "k2-application-settings", "k2-boot-cleanup", "k2-bootsplash", "k2-data-layout",
    "k2-network", "k2-system", "k2-print-watch", "k2-unlocked-ngnix-config", "k2-unlocked-fluidd", "k2-unlocked-mainsail",
    "k2-unlocked-klipper", "k2-unlocked-moonraker", "k2-unlocked-touchscreen",
    "k2-unlocked-camera", "k2-unlocked-creality-bridge", "k2-unlocked-config",
}

def valid_inventory(packages):
    # Keep pre-model and bed-only feeds readable during upgrades.
    return set(packages) - {"k2-timelapse"} in (EXPECTED_PACKAGES, EXPECTED_PACKAGES | {BED_DEBRIS_MODEL},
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


def repository_url(channel, major):
    if channel not in RELEASE_CHANNELS or not re.fullmatch(r"[0-9]+", str(major)):
        raise ValueError("Invalid APK release channel or Platform major")
    base = FEED_URL if channel == "stable" else f"{DEVELOPMENT_FEED_URL}/{channel}"
    return f"{base}/v{major}/{ARCH}/Packages.adb"


def load_registry(path=None, key=None):
    path = path or REGISTRY
    key = key or PUBLIC_KEY
    publication = json.loads(path.read_text())
    if (publication["schema_version"] != 1
            or publication["signing_key_sha256"] != digest(key)):
        raise ValueError("Registry must pin the approved public signing key")
    if set(publication.get("prerelease_channels", {})) - {"alpha", "beta"}:
        raise ValueError("Invalid prerelease feed channels")
    for channel in RELEASE_CHANNELS:
        for major, entry in channel_entries(publication, channel).items():
            if parse_tag(entry["release_tag"])[0] != major or not HASH.fullmatch(entry["sha256"]):
                raise ValueError(f"Invalid {channel} feed registry entry for Platform v{major}")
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
                    or (str(name) not in {"manifest.json", "keys/k2-unlocked.rsa.pub", NOTES} and
                        (len(name.parts) != 2 or name.parts[0] != ARCH
                         or not (name.name.endswith(".apk") or name.name == "Packages.adb")))):
                raise ValueError(f"Unexpected APK bundle path: {member.name}")
        archive.extractall(folder, filter="data")
    manifest = json.loads((folder / "manifest.json").read_text())
    if (manifest["schema_version"] != 1 or manifest["platform_version"] != expected_platform
            or manifest["architecture"] != ARCH or manifest.get("test_only")
            or not manifest.get("signed")):
        raise ValueError("Expected a signed production bundle for the approved Platform version")
    if digest(folder / "keys/k2-unlocked.rsa.pub") != manifest["signing_key_sha256"]:
        raise ValueError("Feed public key checksum mismatch")
    notes = folder / NOTES
    if notes.exists() or "release_notes_sha256" in manifest:
        if not notes.is_file() or digest(notes) != manifest.get("release_notes_sha256"):
            raise ValueError("Release notes checksum mismatch")
        if json.loads(notes.read_bytes()).get("index_sha256") != manifest["index_sha256"]:
            raise ValueError("Release notes belong to a different APK index")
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


def stage(registry, site, *, candidate_bundle=None, channel="stable"):
    publication = load_registry(registry)
    channels = channel_entries(publication, channel)
    candidate_major = None
    if candidate_bundle is not None:
        matches = [major for major, entry in channels.items() if entry["sha256"] == digest(candidate_bundle)]
        if len(matches) != 1:
            raise ValueError("Candidate bundle must match exactly one reviewed registry entry")
        candidate_major = matches[0]
    if not channels:
        return
    trusted_key_sha256 = publication["signing_key_sha256"]
    apk_root = site / ("apk" if channel == "stable" else channel)
    apk_root.mkdir()
    keys = apk_root / "keys"
    keys.mkdir()
    with tempfile.TemporaryDirectory() as directory:
        for major, entry in sorted(channels.items()):
            tag = entry["release_tag"]
            _, platform, _ = parse_tag(tag)
            if major == candidate_major:
                bundle = candidate_bundle
            else:
                download = Path(directory) / major
                download.mkdir()
                run("gh", "release", "download", tag, "--repo", FEED_REPOSITORY,
                    "--pattern", "apk-feed.tar.gz", "--dir", str(download))
                bundle = download / "apk-feed.tar.gz"
            folder = apk_root / f"v{major}"
            manifest = unpack(bundle, folder, platform, entry["sha256"])
            if manifest.get("candidate_channel", "stable") != channel:
                raise ValueError(f"Signed feed does not belong to {channel}")
            verify_signatures(folder, manifest, trusted_key_sha256)
            if "release_notes_sha256" in manifest:
                (folder / NOTES).rename(folder / ARCH / NOTES)
            shutil.copyfile(PUBLIC_KEY, keys / "k2-unlocked.rsa.pub")
            print(f"Staged verified Platform v{major} from {tag}", flush=True)


def install(platform_tar, bundle, destination, scratch):
    """Install approved packages using native host APK, without target service scripts."""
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
    image = verify_signatures(folder, manifest, publication["signing_key_sha256"])
    actual_base_hash = digest(platform_tar)
    compatible = manifest.get("compatible_platforms", {
        manifest["platform_version"]: manifest["platform_rootfs_sha256"]
    })
    if actual_base_hash not in compatible.values():
        raise ValueError("Feed was not validated against the selected Platform rootfs")
    if not valid_inventory(manifest["packages"]):
        raise ValueError("Approved feed lacks the complete firmware package inventory")
    expected = scratch / "expected.txt"
    expected.write_text("".join(f"{name}-{entry['version']}\n"
                                for name, entry in sorted(manifest["packages"].items())))
    repository = repository_url(channel, major)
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
