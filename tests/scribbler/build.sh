#!/bin/bash
# Run in an empty work directory. Keep independent Scribbler changes pinned.
set -euo pipefail
git init -q fork
git -C fork remote add origin https://github.com/carmanspb/scribbler.git
git -C fork fetch --depth=1 origin 2e3c2e61ddc2e12e2aea19bf910c386aaf524fe6
git -C fork checkout -q --detach FETCH_HEAD
echo 'dc3c54c1d3ecbe3210592624802c8987e07cf69b1ba8a802877c39febebffe8d  fork/firmware/unit-boot/cfs.bin' | sha256sum -c -
SCRIBBLER_WORK="$PWD/arm" JOBS=3 bash fork/build.sh k2-arm
cp arm/build-arm/qemu-system-arm qemu
./qemu --version
tar czf emulator.tgz qemu fork/{firmware/unit-boot/cfs.bin,build.sh,LICENSE,patches,qemu,tools/k2-*,host/core/src}
