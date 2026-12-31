"""Compress the guest-only initramfs without changing its contents."""
import gzip
import shutil


MAX_RAM_WORKSPACE = 230 << 20


def compress_initramfs(source, destination):
    # The kernel reserves the input archive until unpack_to_rootfs completes.
    # A compressed input avoids holding two large uncompressed copies in RAM.
    if source.stat().st_size >= MAX_RAM_WORKSPACE:
        raise ValueError('RAM workspace too large')
    with source.open('rb') as raw, destination.open('wb') as output:
        with gzip.GzipFile(filename='', fileobj=output, mode='wb', mtime=0) as archive:
            shutil.copyfileobj(raw, archive)
