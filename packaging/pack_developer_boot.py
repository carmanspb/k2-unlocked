#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Package an assembled ext4 root filesystem for the Platform slot trial."""
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

MANIFEST = 'minimal-image.json'
ROOTFS = 'rootfs.ext4'
BOOT = 'boot.img'


def ext4_geometry(image):
    image.seek(1024)
    superblock = image.read(1024)
    if len(superblock) != 1024 or superblock[56:58] != b'\x53\xef':
        raise ValueError('Expected an ext4 filesystem')
    blocks = struct.unpack_from('<I', superblock, 4)[0]
    shift = struct.unpack_from('<I', superblock, 24)[0]
    if shift > 2:
        raise ValueError('Unsupported developer-boot block size')
    return blocks << (10 + shift)


def pack(base, rootfs, output):
    with zipfile.ZipFile(base) as source:
        if len(source.namelist()) != len(set(source.namelist())):
            raise ValueError('Developer boot bundle contains duplicate entries')
        manifest_entry = source.getinfo(MANIFEST)
        if manifest_entry.file_size > 16384:
            raise ValueError('Developer boot manifest exceeds the stager limit')
        manifest = json.loads(source.read(manifest_entry))
        if (manifest.get('schema') != 1 or manifest.get('profile') != 'minimal-linux'
                or set(manifest.get('files', ())) != {ROOTFS, BOOT}):
            raise ValueError('Unsupported developer boot manifest')
        source.getinfo('stage-once.py')
        for name, expected in manifest['files'].items():
            with source.open(name) as image:
                if hashlib.file_digest(image, 'sha256').hexdigest() != expected:
                    raise ValueError(f'Developer boot input checksum differs: {name}')
        with source.open(ROOTFS) as original, rootfs.open('rb') as assembled:
            expected_size = source.getinfo(ROOTFS).file_size
            if (ext4_geometry(original) != expected_size
                    or ext4_geometry(assembled) != expected_size
                    or rootfs.stat().st_size != expected_size):
                raise ValueError('Assembled filesystem must fit the original slot geometry')

        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.developer-boot-', dir=output.parent) as directory:
            work = Path(directory)
            # Validate, hash and package the same private copy.
            image = work / ROOTFS
            shutil.copyfile(rootfs, image)
            with image.open('rb') as stream:
                if image.stat().st_size != expected_size or ext4_geometry(stream) != expected_size:
                    raise ValueError('Assembled filesystem geometry changed during copying')
                stream.seek(0)
                manifest['files'][ROOTFS] = hashlib.file_digest(stream, 'sha256').hexdigest()
            subprocess.run(['e2fsck', '-fn', str(image)], check=True)
            metadata = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
            package = work / 'image.zip'
            with zipfile.ZipFile(package, 'x', compression=zipfile.ZIP_DEFLATED) as target:
                for entry in source.infolist():
                    if entry.filename not in {MANIFEST, ROOTFS}:
                        with source.open(entry) as incoming, target.open(entry, 'w') as outgoing:
                            shutil.copyfileobj(incoming, outgoing)
                target.write(image, ROOTFS)
                target.writestr(MANIFEST, metadata)
            package.chmod(0o600)
            output.hardlink_to(package)
    return hashlib.sha256(metadata).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path, help='Platform developer-boot ZIP')
    parser.add_argument('--rootfs', required=True, type=Path, help='Assembled ext4 filesystem')
    parser.add_argument('--output', required=True, type=Path, help='New developer-boot ZIP')
    args = parser.parse_args()
    try:
        digest = pack(args.base, args.rootfs, args.output)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{parser.prog}: {error}\n')
    print(f'Manifest SHA-256: {digest}')


if __name__ == '__main__':
    main()
