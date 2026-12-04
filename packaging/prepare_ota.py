#!/usr/bin/env python3
"""Validate pinned artifacts and prepare an offline OTA assembly workspace."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import tempfile

POLICY = json.loads(Path(__file__).with_name("protected-paths.json").read_text())
COMPONENTS = {
    "platform", "config", "klipper", "moonraker", "fluidd", "mainsail",
    "touchscreen", "camera", "creality-bridge", "cartographer",
}
MAX_TREE_BYTES = 512 * 1024 * 1024
MAX_MEMBERS = 100000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keys(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected),
            f"Invalid fields in {label}")


def token(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", value))


def validate_manifest(data):
    keys(data, ["schema_version", "version", "target", "artifacts"], "manifest")
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "Unsupported manifest schema")
    require(token(data["version"]), "Invalid distribution version")
    keys(data["target"], ["model", "board", "structure_revision"], "target")
    require(all(token(v) for v in data["target"].values()), "Invalid hardware selectors")
    require(isinstance(data["artifacts"], list) and data["artifacts"], "Artifacts are required")
    identities = set()
    destinations = set()
    for item in data["artifacts"]:
        keys(item, ["component", "repository", "version", "kind", "filename", "sha256"], "artifact")
        component = item["component"]
        require(isinstance(component, str) and component in COMPONENTS, "Unknown component")
        repo = item["repository"]
        require(isinstance(repo, str) and bool(re.fullmatch(
            rf"[A-Za-z0-9_.-]+/k2-unlocked-{re.escape(component)}", repo)), "Invalid component repository")
        require(token(item["version"]) and item["version"].lower() not in
                {"latest", "main", "master", "develop", "head"}, "Use a pinned component release")
        require(item["kind"] in ("rootfs-tree", "kernel"), "Unsupported artifact kind")
        require(item["kind"] != "kernel" or component == "platform", "Only platform supplies the kernel")
        require(token(item["filename"]) and item["filename"] not in (".", ".."), "Unsafe artifact filename")
        require(isinstance(item["sha256"], str) and bool(re.fullmatch(r"[a-f0-9]{64}", item["sha256"])), "Invalid SHA-256")
        identity = (component, item["kind"])
        require(identity not in identities, "Duplicate component artifact")
        identities.add(identity)
        destination = (component, item["filename"])
        require(destination not in destinations, "Duplicate staged artifact path")
        destinations.add(destination)
    require({("platform", "kernel"), ("platform", "rootfs-tree")} <= identities,
            "Own platform kernel and rootfs-tree artifacts are required")


def archive_path(name, *, web_assets=False):
    require(isinstance(name, str) and not name.startswith("/") and "\\" not in name,
            "Absolute or ambiguous archive path")
    parts = name.split("/")
    require(".." not in parts, "Archive path traversal")
    path = PurePosixPath(name).as_posix()
    require(path != ".", "Unexpected archive root entry")
    web_path = web_assets and (path in {"var", "var/www"} or path.startswith("var/www/"))
    require(path.split("/")[0] in POLICY["allowed_roots"] or web_path,
            f"Forbidden root: {path}")
    check_protected_path(path)
    return path


def check_protected_path(path):
    """Reject device state and credentials in a canonical archive path."""
    require(not any(path == p or any(path.startswith(p + suffix) for suffix in ("/", ".", "_", "-"))
                    for p in POLICY["protected_paths"]),
            f"Protected path: {path}")
    require(not any(any(p == name or any(p.startswith(name + suffix) for suffix in (".", "_", "-"))
                        for name in POLICY["protected_names"]) or ".key" in PurePosixPath(p).suffixes
                    or p.startswith("ssh_host_") for p in PurePosixPath(path).parts),
            f"Protected identity or credential filename: {path}")


def check_payload_content(stream, path, *, allow_reference_text=False):
    tail = b""
    private_key = rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    if allow_reference_text and stream.read(4) == b"\x7fELF":
        # Static crypto libraries embed PEM label strings. A PEM block starts
        # its actual contents on the following line.
        private_key += rb"\r?\n[^\x00]"
    stream.seek(0)
    while chunk := stream.read(65536):
        sample = tail + chunk
        require(not re.search(private_key, sample),
                f"Private key content: {path}")
        if path.endswith(".cfg") and b"SAVE_CONFIG" in sample:
            require(allow_reference_text and not re.search(
                rb"(?m)^#\*# [^\r\n]*\bSAVE_CONFIG\b", sample),
                f"Saved printer calibration in template: {path}")
        tail = sample[-128:]


def inspect_tree(archive, owners):
    count = size = files = 0
    with tarfile.open(archive, "r:*") as bundle:
        for member in bundle:
            count += 1
            require(count <= MAX_MEMBERS, "Too many archive entries")
            # A root directory record carries no payload; permit common tar output.
            if member.isdir() and member.name in (".", "./"):
                continue
            path = archive_path(member.name)
            require(member.isfile() or member.isdir(), f"Links and special entries are forbidden: {path}")
            require(not member.mode & 0o7000, f"Privileged file mode: {path}")
            require(not member.sparse, f"Sparse files are unsupported: {path}")
            require(not member.pax_headers, f"Extended archive metadata is unsupported: {path}")
            kind = "directory" if member.isdir() else "file"
            require(path not in owners or kind == owners[path] == "directory", f"Path collision: {path}")
            for parent in PurePosixPath(path).parents:
                if str(parent) == ".":
                    continue
                require(owners.get(str(parent)) != "file", f"File used as parent: {path}")
                owners.setdefault(str(parent), "directory")
            owners[path] = kind
            size += member.size
            require(0 <= member.size and size <= MAX_TREE_BYTES, "Archive size limit exceeded")
            if member.isfile():
                files += 1
                with bundle.extractfile(member) as stream:
                    check_payload_content(stream, path)
    require(files > 0, "Rootfs artifact contains no files")


def prepare(manifest, artifacts_dir, work_dir):
    data = json.loads(manifest.read_text())
    validate_manifest(data)
    require(not work_dir.exists() and not work_dir.is_symlink(), "Workspace already exists")
    work_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ota-prepare-", dir=work_dir.parent) as temporary:
        stage = Path(temporary) / "workspace"
        stage.mkdir()
        owners = {}
        for item in data["artifacts"]:
            source = artifacts_dir / item["filename"]
            require(source.is_file() and not source.is_symlink(), "Missing or linked input artifact")
            target = stage / "inputs" / item["component"] / item["filename"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            with target.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            require(digest == item["sha256"], f"Checksum mismatch: {item['component']}")
            if item["kind"] == "rootfs-tree":
                inspect_tree(target, owners)
        for directory in ("rootfs", "image", "output"):
            (stage / directory).mkdir()
        (stage / "manifest.json").write_text(json.dumps(data, indent=2) + "\n")
        (stage / "protected-paths.json").write_text(json.dumps(POLICY, indent=2) + "\n")
        (stage / "preparation.json").write_text(json.dumps({
            "stage": "inputs-validated", "ota_image_created": False,
            "paths": dict(sorted(owners.items())),
        }, indent=2) + "\n")
        require(not work_dir.exists(), "Workspace was created by another process")
        stage.rename(work_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--artifacts-dir", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        prepare(args.manifest, args.artifacts_dir, args.work_dir)
    except (ValueError, OSError, tarfile.TarError) as error:
        parser.exit(1, f"Preparation failed: {error}\n")
    print("Inputs validated and staged. No OTA image was built or installed.")


if __name__ == "__main__":
    main()
