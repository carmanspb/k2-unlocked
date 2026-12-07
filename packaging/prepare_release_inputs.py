"""Fetch exact Platform and approved signed feed assets for firmware assembly."""

import argparse
import json
from pathlib import Path
import re

from apk_feed import FEED_REPOSITORY, VERSION, digest, load_registry, parse_tag, run
from verify_trial_inputs import verify

PLATFORM = "carmanspb/k2-unlocked-platform"
PLATFORM_ASSETS = {
    "platform": "rootfs.tar",
    "kernel": "kernel-bundle.tar",
    "platform-tools": "platform-tools.tar",
}


def release(repository, tag, *, allow_prerelease=False):
    record = json.loads(run("gh", "api", f"repos/{repository}/releases/tags/{tag}"))
    if record["draft"] or (record["prerelease"] and not allow_prerelease):
        raise ValueError(f"Expected a published release: {repository}@{tag}")
    revision = json.loads(run("gh", "api", f"repos/{repository}/commits/{tag}"))["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Release does not resolve to an exact Git revision")
    return record, revision


def fetch_asset(repository, tag, release_record, name, directory, checksum=None):
    asset = next((item for item in release_record["assets"] if item["name"] == name), None)
    if not asset or Path(name).name != name:
        raise ValueError(f"Missing release asset {repository}@{tag}: {name}")
    run("gh", "release", "download", tag, "--repo", repository,
        "--pattern", name, "--dir", str(directory))
    actual = digest(directory / name)
    if checksum is not None and actual != checksum:
        raise ValueError(f"Release manifest checksum differs: {name}")
    if asset.get("digest") and asset["digest"] != f"sha256:{actual}":
        raise ValueError(f"GitHub release asset checksum differs: {name}")
    return actual


def prepare(platform_version, directory, output):
    if not VERSION.fullmatch(platform_version):
        raise ValueError("Select a published Platform version in X.Y.Z format, optionally with a prerelease suffix")
    major = platform_version.split(".", 1)[0]
    entry = load_registry()["channels"].get(major)
    if entry is None:
        raise ValueError(f"No approved feed for Platform v{major}")
    feed_tag = entry["release_tag"]
    if parse_tag(feed_tag)[0] != major:
        raise ValueError("Approved feed belongs to another Platform major")
    directory.mkdir(parents=True, exist_ok=False)
    platform_tag = "v" + platform_version
    platform, revision = release(PLATFORM, platform_tag, allow_prerelease=True)
    fetch_asset(PLATFORM, platform_tag, platform, "distribution-assets.json", directory)
    asset_manifest = json.loads((directory / "distribution-assets.json").read_text())
    if (asset_manifest["schema"] != 1 or asset_manifest["platform_version"] != platform_version
            or asset_manifest["source_revision"] != revision
            or set(asset_manifest["files"]) != set(PLATFORM_ASSETS.values())):
        raise ValueError("Platform distribution asset manifest does not match the published release")
    artifacts = {}
    for role, filename in PLATFORM_ASSETS.items():
        sha = fetch_asset(PLATFORM, platform_tag, platform, filename, directory, asset_manifest["files"][filename])
        artifacts[role] = {"repository": PLATFORM, "branch": "main", "revision": revision,
                           "filename": filename, "sha256": sha}
    feed, feed_revision = release(FEED_REPOSITORY, feed_tag, allow_prerelease=True)
    filename = "apk-feed.tar.gz"
    sha = fetch_asset(FEED_REPOSITORY, feed_tag, feed, filename, directory, entry["sha256"])
    artifacts["apk-feed"] = {"repository": FEED_REPOSITORY, "branch": "main",
                             "revision": feed_revision, "filename": filename, "sha256": sha}
    manifest = {"schema": 2, "artifacts": artifacts}
    verify(manifest, directory)
    with output.open("x") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform-version", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.platform_version, args.artifacts, args.output)
