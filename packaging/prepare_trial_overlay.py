#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Prepare application payloads and trial settings for the slot-trial overlay."""
import argparse
import gzip
from pathlib import Path
import re
import shutil
import tarfile
import tempfile


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def install_web(site, source, config, root):
    destination = root / 'var/www' / site
    shutil.copytree(source, destination)
    copy_file(config / site / 'config.json', destination / 'config.json')
    for asset in (destination / 'assets').rglob('*'):
        if asset.suffix not in {'.js', '.css'} or not asset.is_file():
            continue
        data = asset.read_bytes()
        compressed = gzip.compress(data, mtime=0)
        if len(compressed) + 4096 < len(data):
            asset.with_name(asset.name + '.gz').write_bytes(compressed)
            # Keep the original URI visible to nginx try_files.
            asset.write_bytes(b'')


def prepare(args, root):
    config = args.config / 'config'
    services = args.config / 'init.d'
    applications = root / 'usr/lib/k2-unlocked'
    for name, source, entry in (
        ('klipper', args.klipper, 'klippy/klippy.py'),
        ('moonraker', args.moonraker, 'moonraker/moonraker.py'),
    ):
        if not (source / entry).is_file():
            raise ValueError(f'{name} payload must include {entry}')
        if name == 'klipper':
            shutil.copytree(source, applications / name,
                            ignore=lambda directory, names: {'config', 'docs'} if Path(directory).resolve() == source.resolve() else set())
        else:
            shutil.copytree(source, applications / name)
    with tarfile.open(applications / 'klipper-reference.tar.gz', 'w:gz') as archive:
        for directory in ('config', 'docs'):
            reference = args.klipper / directory
            if not reference.is_dir():
                raise ValueError(f'Klipper payload must include {directory}/ for Moonraker')
            for path in [reference, *sorted(reference.rglob('*'))]:
                if path.is_symlink() or not (path.is_dir() or path.is_file()):
                    raise ValueError(f'Unsupported Klipper reference file: {path}')
                archive.add(path, arcname=path.relative_to(args.klipper), recursive=False)
    if args.klipper_version:
        (applications / 'klipper/klippy/.version').write_text(args.klipper_version + '\n')

    cartographer = args.klipper / 'lib/cartographer/cartographer/extra.py'
    if not cartographer.is_file() and not (cartographer.parent / 'extra/__init__.py').is_file():
        raise ValueError('Klipper payload must include the bundled lib/cartographer runtime')
    camera = applications / 'camera/k2-camera'
    copy_file(args.camera, camera)
    camera.chmod(0o755)

    for name in ('klipper', 'moonraker', 'camera'):
        source = services / f'k2-{name}'
        destination = root / 'etc/init.d' / source.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        text = source.read_text().replace('need localmount k2-provision', 'need localmount k2-storage')
        if name == 'camera':
            text = text.replace('camera_logs:=/var/log/k2-unlocked}',
                                'camera_logs:=/var/log/k2-unlocked/camera}')
            text = text.replace('checkpath --directory --mode 0755 "$camera_logs"',
                                'checkpath --directory --mode 0750 --owner "$command_user" "$camera_logs"')
        destination.write_text(re.sub(r'^    use k2-storage\n', '', text, flags=re.M))
        destination.chmod(0o755)

    setup = root / 'usr/libexec/k2-unlocked/setup-developer-trial'
    copy_file(Path(__file__).with_name('setup-developer-trial.sh'), setup)
    setup.chmod(0o755)

    defaults = root / 'etc/k2-unlocked/defaults/trial'
    defaults.mkdir(parents=True)
    for fragment in (config / 'klipper').glob('*.cfg'):
        copy_file(fragment, defaults / fragment.name)
    copy_file(args.profile, defaults / 'printer.cfg')
    copy_file(config / 'camera/camera.json', defaults / 'camera.json')
    moonraker = (config / 'moonraker/moonraker.conf').read_text()
    moonraker = re.sub(r'^\[timelapse\][^\n]*\n(?:(?!^\[).)*', '', moonraker, flags=re.M | re.S)
    (defaults / 'moonraker.conf').write_text(moonraker.rstrip() + '''

[webcam chamber]
service: webrtc-go2rtc
stream_url: /webcam/stream.html?src=chamber
snapshot_url: /webcam/api/frame.jpeg?src=chamber
''')

    install_web('fluidd', args.fluidd, config, root)
    install_web('mainsail', args.mainsail, config, root)
    nginx = root / 'etc/nginx'
    shutil.copytree(config / 'nginx/snippets', nginx / 'snippets')
    web = nginx / 'snippets/k2-web.conf'
    web.write_text('gzip_static always;\ngunzip on;\n' + web.read_text())
    sites = nginx / 'http.d'
    sites.mkdir()
    website = (config / 'nginx/k2-unlocked.conf').read_text()
    website = re.sub(r'^\s*listen \[::\]:[^\n]*\n', '\n', website, flags=re.M)
    (sites / 'k2-unlocked.conf').write_text(
        website.replace('root /run/k2-unlocked/web/current;', 'root /var/www/fluidd;')
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('klipper', 'moonraker', 'camera', 'fluidd', 'mainsail', 'config', 'profile', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--klipper-version', help='Source revision for exports without Git metadata')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('The output directory already exists')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix='.trial-overlay-', dir=args.output.parent) as directory:
            root = Path(directory) / 'root'
            prepare(args, root)
            root.rename(args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f'{parser.prog}: {error}\n')


if __name__ == '__main__':
    main()
