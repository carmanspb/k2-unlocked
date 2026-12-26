#!/bin/bash
# Run in an empty work directory. Keep independent Scribbler changes pinned.
set -euo pipefail
git init -q fork
git -C fork remote add origin https://github.com/carmanspb/scribbler.git
git -C fork fetch --depth=1 origin 369d62f9fa1cfbdffbf4da285e0b8d61672a5286
git -C fork checkout -q --detach FETCH_HEAD
overlay() {
    git -C fork fetch --depth=1 origin "$1"
    git -C fork restore --source="$1" -- "$2"
}
overlay d85157140f9358f324938a11bbc46aaa59e382a4 qemu/hw/arm/t113_rs485.c
overlay 42b80cbc9cd7647555647a18f582ad843dd1309a tools/k2-plus
overlay 29ac4d1fe27fb4d363fce72c788faa817ee41ac1 tools/k2-klipper
SCRIBBLER_WORK="$PWD/arm" JOBS=3 bash fork/build.sh k2-arm
cp arm/build-arm/qemu-system-arm qemu
./qemu --version
tar czf emulator.tgz qemu fork/{build.sh,LICENSE,patches,qemu,tools/k2-*,host/core/src}
