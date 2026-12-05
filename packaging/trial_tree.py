"""Archive tree operations shared by the assembled trial stages."""

import io
from pathlib import PurePosixPath
import tarfile

from prepare_ota import require


def names(archive):
    """Index a tar by canonical path, rejecting ambiguous entries."""
    result = {}
    for member in archive:
        raw = member.name
        require(not raw.startswith("/") and "\\" not in raw and ".." not in raw.split("/"),
                f"Unsafe archive member: {raw}")
        path = PurePosixPath(raw).as_posix()
        if path == ".":
            require(member.isdir(), "Expected a directory for the archive root")
            continue
        require(path not in result, f"Duplicate archive member: {path}")
        result[path] = member
    return result


def read_member(archive, members, name, limit=4 * 1024 * 1024):
    info = members.get(name)
    require(info is not None and info.isfile() and info.size <= limit,
            f"Missing or oversized regular input: {name}")
    with archive.extractfile(info) as stream:
        return stream.read()


class Overlay:
    def __init__(self):
        self.entries = {}

    def ensure_directory(self, name):
        if name in self.entries:
            require(self.entries[name][0].isdir(), f"Expected directory: {name}")
            return
        if (parent := PurePosixPath(name).parent.as_posix()) != ".":
            self.ensure_directory(parent)
        entry = tarfile.TarInfo(name)
        entry.type = tarfile.DIRTYPE
        entry.mode = 0o755
        self.entries[name] = (entry, None)

    def _add(self, entry, source):
        require(entry.name not in self.entries, f"Conflicting overlay member: {entry.name}")
        parent = PurePosixPath(entry.name).parent.as_posix()
        if parent != ".":
            self.ensure_directory(parent)
        self.entries[entry.name] = entry, source

    def contents(self, name, data, mode=0o644):
        entry = tarfile.TarInfo(name)
        entry.size = len(data)
        entry.mode = mode
        self._add(entry, lambda: io.BytesIO(data))

    def regular(self, name, archive, member, mode=None):
        require(member.isfile(), f"Expected a regular input file: {member.name}")
        entry = tarfile.TarInfo(name)
        entry.size = member.size
        entry.mode = mode if mode is not None else (0o755 if member.mode & 0o111 else 0o644)
        self._add(entry, lambda: archive.extractfile(member))

    def link(self, name, target):
        entry = tarfile.TarInfo(name)
        entry.type = tarfile.SYMTYPE
        entry.mode = 0o777
        entry.linkname = target
        self._add(entry, None)

    def _check_replacements(self, members, replace):
        for path in replace:
            require(path in self.entries, f"Missing explicit replacement: {path}")
        for path, (entry, _) in self.entries.items():
            if path not in members:
                continue
            if entry.isdir() and members[path].isdir():
                continue
            require(path in replace and entry.isfile() and members[path].isfile(),
                    f"Overlay conflicts with Platform member: {path}")

    def _write_entries(self, target, base, members, replace):
        for path, entry in members.items():
            if path in replace:
                continue
            if entry.isfile():
                with base.extractfile(entry) as source:
                    target.addfile(entry, source)
            else:
                target.addfile(entry)
        for path, (entry, source) in self.entries.items():
            if entry.isdir() and path in members:
                continue
            if source:
                with source() as stream:
                    target.addfile(entry, stream)
            else:
                target.addfile(entry)

    def write(self, output, base, members, replace):
        self._check_replacements(members, replace)
        with tarfile.open(output, "w", format=tarfile.PAX_FORMAT) as target:
            self._write_entries(target, base, members, replace)
