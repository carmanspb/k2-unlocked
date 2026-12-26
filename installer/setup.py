#!/usr/bin/env python3
"""Download and unpack verified K2 Unlocked firmware."""
import argparse
import hashlib
import fcntl
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import zipfile

REPOSITORY = 'carmanspb/k2-unlocked'
LATEST = 'https://api.github.com/repos/' + REPOSITORY + '/releases/latest'
RELEASES = 'https://api.github.com/repos/' + REPOSITORY + '/releases/tags/'
DEFAULT_DIRECTORY = Path('/mnt/UDISK/k2-unlocked/installation/package')
MAX_BYTES = 512 * 1024 * 1024
REQUIRED = {'boot.img', 'rootfs.ext4', 'manifest.json', 'k2-install.py', 'k2-switch.py', 'k2-cleanup.py', 'README.md'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fetch(url, target, limit):
    require(url.startswith('https://'), 'Downloads must use HTTPS.')
    request = Request(url, headers={'User-Agent': 'K2-Unlocked-setup', 'Accept': 'application/vnd.github+json'})
    size = 0
    digest = hashlib.sha256()
    with urlopen(request, timeout=60) as response, target.open('xb') as stream:
        require(response.geturl().startswith('https://'), 'Download redirected away from HTTPS.')
        while True:
            block = response.read(128 * 1024)
            if not block:
                break
            size += len(block)
            require(size <= limit, 'Download exceeds its size limit.')
            stream.write(block)
            digest.update(block)
    return digest.hexdigest()


def stable_assets(release, requested_tag=None):
    tag = release.get('tag_name', '')
    require(release.get('draft') is False and
            (tag == requested_tag if requested_tag else
             release.get('prerelease') is False and re.fullmatch(r'v\d+\.\d+\.\d+', tag)),
            'A published release with the requested tag is required.' if requested_tag else
            'A public stable firmware release is required.')
    name = 'k2-unlocked-' + tag + '.zip'
    assets = release.get('assets', [])
    selected = []
    for filename in (name, name + '.sha256'):
        matches = [asset for asset in assets if asset.get('name') == filename]
        require(len(matches) == 1, 'The stable release does not contain the expected firmware and checksum.')
        asset = matches[0]
        expected = 'https://github.com/' + REPOSITORY + '/releases/download/' + tag + '/' + filename
        require(asset.get('browser_download_url') == expected, 'Unexpected firmware download address.')
        selected.append(expected)
    return tag, name, selected


def verify_checksum(path, name, digest):
    fields = path.read_text(encoding='ascii').split()
    require(len(fields) == 2 and fields[0] == digest and fields[1].lstrip('*') == name,
            'Firmware download checksum does not match. Nothing was installed.')


def checked_entries(bundle):
    entries = bundle.infolist()
    names = [entry.filename for entry in entries]
    require(len(entries) <= 4096 and len(set(names)) == len(names), 'Duplicate or excessive ZIP entries.')
    require(sum(entry.file_size for entry in entries) <= MAX_BYTES, 'Unpacked firmware is too large.')
    require(REQUIRED <= set(names), 'The firmware package is missing installation files.')
    require(bundle.getinfo('manifest.json').file_size <= 1024 * 1024, 'Firmware manifest is too large.')
    for entry in entries:
        path = PurePosixPath(entry.filename)
        kind = stat.S_IFMT(entry.external_attr >> 16)
        require(not path.is_absolute() and '..' not in path.parts and '\\' not in entry.filename
                and path.as_posix() == entry.filename.rstrip('/'), 'Unsafe firmware archive path.')
        require(entry.filename in REQUIRED or (path.parts and path.parts[0] == 'licenses'),
                'Unexpected firmware archive file.')
        require(not entry.flag_bits & 1 and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                and kind in (0, stat.S_IFREG, stat.S_IFDIR)
                and (kind != stat.S_IFDIR or entry.is_dir()), 'Unsupported firmware archive entry.')
    return entries


def unpack(archive, destination):
    with zipfile.ZipFile(archive) as bundle:
        entries = checked_entries(bundle)
        require(shutil.disk_usage(destination.parent).free > sum(e.file_size for e in entries) + 8 * 1024 * 1024,
                'Not enough free space to unpack firmware.')
        destination.mkdir(mode=0o700)
        for entry in entries:
            target = destination / entry.filename
            if entry.is_dir():
                target.mkdir(mode=0o700, parents=True, exist_ok=True)
            else:
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with bundle.open(entry) as source, target.open('xb') as stream:
                    shutil.copyfileobj(source, stream, 128 * 1024)
                target.chmod(0o600)
        manifest = json.loads((destination / 'manifest.json').read_text())
        require(manifest.get('profile') == 'firmware' and manifest.get('schema') == 1,
                'This is not a full K2 Unlocked firmware package.')


def prepare(destination, release_tag=None):
    require(not os.path.lexists(destination), 'The firmware folder already exists. Keep it and use a new empty destination.')
    parent = destination.parent.resolve(strict=True)
    require(parent.is_dir(), 'The download destination must have an existing parent folder.')
    destination = parent / destination.name
    with tempfile.TemporaryDirectory(prefix='.download-', dir=parent) as temporary:
        scratch = Path(temporary)
        marker = scratch / '.download-owner'
        with marker.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(b'k2-unlocked-install-download-v1\n')
            stream.flush()
            os.fsync(stream.fileno())
        descriptor = os.open(scratch, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        metadata = scratch / 'release.json'
        release_url = RELEASES + release_tag if release_tag else LATEST
        try:
            fetch(release_url, metadata, 1024 * 1024)
        except HTTPError as error:
            if error.code == 404:
                error.close()
                message = (f'Published firmware release {release_tag} was not found.' if release_tag else
                           'No public stable firmware is available. Drafts and prereleases are not selected.')
                raise ValueError(message) from error
            raise
        tag, name, urls = stable_assets(json.loads(metadata.read_text()), release_tag)
        print('Downloading K2 Unlocked ' + tag + '...', flush=True)
        archive, checksum = scratch / name, scratch / (name + '.sha256')
        digest = fetch(urls[0], archive, MAX_BYTES)
        fetch(urls[1], checksum, 4096)
        verify_checksum(checksum, name, digest)
        unpack(archive, scratch / 'firmware')
        (scratch / 'firmware').rename(destination)
    print('Firmware downloaded and verified. No firmware has been installed.')
    print('Next: cd ' + str(destination))
    print('Then: python3 k2-install.py --boot-once')


STOCK_TARGETS = {'F008': ('K2 Plus', (1, 1, 5, 5)), 'F012': ('K2 Pro', (1, 1, 8, 3)),
                 'F021': ('Base K2', None)}


def check_stock_target():
    """Run before downloading anything, including a locally supplied archive."""
    try:
        factory = subprocess.check_output(['/usr/bin/keybox', '-r', 'model'], timeout=10,
                                          stderr=subprocess.DEVNULL, text=True)
        records = re.findall(r'(?m)^(?:\[sst\] )?model = (.*)$', factory)
        if len(records) != 1 or records[0] not in STOCK_TARGETS:
            raise ValueError('Cannot identify a supported factory printer model.')
        model, minimum = STOCK_TARGETS[records[0]]
        if minimum is None:
            raise ValueError('Base K2 cannot install K2 Unlocked. Only the read-only compatibility '
                             'report is available on stock firmware 1.1.7.1 or later.')
        version = subprocess.check_output(['fw_printenv', '-n', 'version'], timeout=10,
                                          stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError) as error:
        raise ValueError('Cannot read the printer model or stock version. Run from stock Creality firmware.') from error
    if not re.fullmatch(r'V?[0-9]{1,4}(?:\.[0-9]{1,4}){2,3}', version):
        raise ValueError('Cannot determine the stock Creality firmware version.')
    parts = tuple(map(int, version.lstrip('V').split('.')))
    if parts + (0,) * (4 - len(parts)) < minimum:
        needed = '.'.join(map(str, minimum))
        raise ValueError(f'{model} has stock firmware {version}. Update Creality firmware to '
                         f'{needed} or later before continuing.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=None)
    parser.add_argument('--release', help='Exact published firmware release tag, including prereleases')
    args = parser.parse_args()
    try:
        if args.release is not None:
            require(re.fullmatch(r'v\d+\.\d+\.\d+(?:-[A-Za-z0-9][A-Za-z0-9.-]*)?', args.release),
                    'Use a full release tag such as v0.1.0-alpha.1.')
        require(os.geteuid() == 0, 'Run setup from a root SSH session on the printer.')
        check_stock_target()
        os.umask(0o077)
        destination = args.directory
        if destination is None:
            destination = DEFAULT_DIRECTORY
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            prepare(destination, args.release)
        finally:
            os.close(descriptor)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, 'Setup stopped: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
