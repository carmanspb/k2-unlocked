"""Create a test-only guest from the selected kernel and verified APK install."""
import hashlib
import json
import tarfile
import zipfile
from pathlib import Path

from trial_tree import names, read_member
from verify_trial_inputs import verify


def package(work, destination):
    manifest = json.loads((work / 'inputs.json').read_text())
    paths = verify(manifest, work / 'artifacts')
    with tarfile.open(paths['kernel']) as archive:
        files = names(archive)
        kernel = json.loads(read_member(archive, files, 'manifest.json'))
        name = kernel['boot_image']
        boot = read_member(archive, files, name, 16 * 1024 * 1024)
    if kernel['model'] != 'shared' or hashlib.sha256(boot).hexdigest() != kernel['files'][name]:
        raise ValueError('Expected verified shared kernel')
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as out:
        out.writestr('boot.img', boot)
        out.writestr('manifest.json', json.dumps(dict(
            models=['k2-plus', 'k2-pro'], kernel_release=kernel['module_release'],
            firmware_version='APK-only test guest')))
        out.write(work / 'package-check.tar', 'installed.tar')
    with destination.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    destination.with_suffix('.zip.sha256').write_text(digest + '\n')


if __name__ == '__main__':
    package(Path('work-release'), Path('klipper-guest.zip'))
