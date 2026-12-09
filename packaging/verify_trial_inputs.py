#!/usr/bin/env python3
"""Verify local or release artifacts before assembling a K2 firmware trial."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from prepare_ota import keys, require, token


REPOSITORIES = {
    "platform": "k2-unlocked-platform",
    "kernel": "k2-unlocked-platform",
    "platform-tools": "k2-unlocked-platform",
    "platform-services": "k2-unlocked-platform-services",
    "config": "k2-unlocked-config",
    "klipper": "k2-unlocked-klipper",
    "moonraker": "k2-unlocked-moonraker",
    "camera": "k2-unlocked-camera",
    "touchscreen": "k2-unlocked-touchscreen",
    "fluidd": "k2-unlocked-fluidd",
    "mainsail": "k2-unlocked-mainsail",
}


APK_REPOSITORIES = {role: REPOSITORIES[role] for role in ("platform", "kernel", "platform-tools")}
APK_REPOSITORIES["apk-feed"] = "k2-unlocked-package-feed"


ASSEMBLY_INPUTS_DIGEST = "etc/k2-unlocked/assembly-inputs.sha256"


def manifest_digest(manifest):
    encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


@contextmanager
def open_artifact(path):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as artifact:
        info = os.fstat(artifact.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size > 0,
                f"Expected a nonempty regular artifact: {path.name}")
        yield artifact


def artifact_digest(path):
    with open_artifact(path) as artifact:
        return hashlib.file_digest(artifact, "sha256").hexdigest()


def verify(manifest, directory):
    keys(manifest, {"schema", "artifacts"}, "trial inputs")
    require(type(manifest["schema"]) is int and manifest["schema"] in (1, 2),
            "Unsupported trial input manifest schema")
    repositories = APK_REPOSITORIES if manifest["schema"] == 2 else REPOSITORIES
    keys(manifest["artifacts"], repositories, "trial artifact roles")
    filenames = set()
    for role, repo in repositories.items():
        artifact = manifest["artifacts"][role]
        keys(artifact, {"repository", "branch", "revision", "filename", "sha256"}, role)
        repository = artifact["repository"]
        relay = manifest["schema"] == 2 and role == "apk-feed" and repository == "carmanspb/k2-unlocked"
        require(relay or (isinstance(repository, str) and re.fullmatch(rf"[A-Za-z0-9_.-]+/{repo}", repository)),
                f"Unexpected repository for {role}")
        require(not relay or artifact["branch"] == "main", "Use the main coordinator for a Root feed relay")
        require(isinstance(artifact["branch"], str)
                and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", artifact["branch"]),
                f"Invalid source branch for {role}")
        require(isinstance(artifact["revision"], str)
                and re.fullmatch(r"[0-9a-f]{40}", artifact["revision"]),
                f"Expected an exact Git revision for {role}")
        filename = artifact["filename"]
        require(token(filename) and filename not in filenames, f"Invalid or duplicate artifact for {role}")
        filenames.add(filename)
        require(isinstance(artifact["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"]),
                f"Expected a SHA-256 for {role}")
        require(artifact_digest(directory / filename) == artifact["sha256"], f"Artifact digest differs: {role}")
    platform = manifest["artifacts"]["platform"]
    tools = manifest["artifacts"]["platform-tools"]
    require((tools["repository"], tools["revision"]) == (platform["repository"], platform["revision"]),
            "Platform tooling and its root filesystem must come from the same revision")
    return {role: directory / artifact["filename"] for role, artifact in manifest["artifacts"].items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    try:
        paths = verify(json.loads(args.manifest.read_text()), args.artifacts)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Trial inputs failed verification: {error}\n")
    for role in sorted(paths):
        print(f"Verified {role}: {paths[role].name}")


if __name__ == "__main__":
    main()
