#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Install a prepared firmware overlay in the Platform developer-boot base."""
import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

from pack_developer_boot import MANIFEST, ROOTFS, pack
from prepare_ota import archive_path, check_payload_content

SAFE_PATH = re.compile(r'/[a-zA-Z0-9_./@+~-]+')


def debugfs(image, *arguments):
    result = subprocess.run(['debugfs', *arguments, str(image)], check=True,
                            capture_output=True, text=True, cwd=image.parent,
                            env={**os.environ, 'LC_ALL': 'C'})
    errors = result.stderr.splitlines()
    if errors and errors[0].startswith('debugfs '):
        errors.pop(0)
    return result.stdout, errors


def overlay_image(image, overlay):
    """Add files without replacing base files or following image symlinks."""
    commands = []
    for host in sorted(overlay.rglob('*')):
        path = archive_path(host.relative_to(overlay).as_posix(), web_assets=True)
        target = '/' + path
        if not SAFE_PATH.fullmatch(target):
            raise ValueError(f'Unsupported overlay path: {target}')
        mode = host.lstat().st_mode
        if stat.S_ISDIR(mode):
            output, errors = debugfs(image, '-R', f'stat {target}')
            if errors and all('File not found by ext2_lookup' in line for line in errors):
                commands.append(f'mkdir {target}')
            elif errors or not re.search(r'Type:\s+directory\b', output):
                raise ValueError(f'Overlay directory conflicts with the base: {target}')
        elif stat.S_ISREG(mode):
            if path in {'var', 'var/www'}:
                raise ValueError(f'Expected overlay directory: {target}')
            # debugfs resolves the source relative to its own working directory.
            source = image.parent / 'payload' / str(len(commands))
            with os.fdopen(os.open(host, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise ValueError(f'Unsupported overlay file type: {target}')
                with source.open('xb') as snapshot:
                    shutil.copyfileobj(stream, snapshot)
            with source.open('rb') as snapshot:
                check_payload_content(snapshot, path, allow_reference_text=True)
            commands.append(f'write payload/{source.name} {target}')
            permissions = 0o755 if mode & 0o111 else 0o644
            commands.append(f'set_inode_field {target} mode 0{stat.S_IFREG | permissions:o}')
            commands.append(f'set_inode_field {target} mtime @0')
        else:
            raise ValueError(f'Unsupported overlay file type: {target}')

    if not commands:
        raise ValueError('The firmware overlay is empty')
    batch = image.parent / 'overlay.debugfs'
    batch.write_text('\n'.join(commands) + '\n')
    _, errors = debugfs(image, '-w', '-f', str(batch))
    if errors:
        raise ValueError('Cannot install firmware overlay:\n' + '\n'.join(errors))


def assemble(base, overlay, output):
    if not overlay.is_dir():
        raise ValueError('Expected a directory containing the prepared firmware overlay')
    with tempfile.TemporaryDirectory(prefix='k2-assembly-') as directory:
        work = Path(directory)
        image = work / ROOTFS
        (work / 'payload').mkdir()
        with zipfile.ZipFile(base) as archive:
            entry = archive.getinfo(MANIFEST)
            if entry.file_size > 16384:
                raise ValueError('Developer boot manifest exceeds the stager limit')
            manifest = json.loads(archive.read(entry))
            if manifest.get('layout') == 'squashfs-overlay':
                raise ValueError('Stage the complete trial tree before packing a SquashFS slot')
            with archive.open(ROOTFS) as source, image.open('xb') as target:
                shutil.copyfileobj(source, target)
        overlay_image(image, overlay)
        return pack(base, image, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path, help='Platform developer-boot ZIP')
    parser.add_argument('--overlay', required=True, type=Path, help='Prepared firmware filesystem tree')
    parser.add_argument('--output', required=True, type=Path, help='New developer-boot ZIP')
    args = parser.parse_args()
    try:
        digest = assemble(args.base, args.overlay, args.output)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{parser.prog}: {error}\n')
    print(f'Manifest SHA-256: {digest}')


if __name__ == '__main__':
    main()
