#!/bin/bash
# Run in an empty work directory or with fork already checked out by CI.
set -euo pipefail
if [[ ! -d fork/.git ]]; then
    ref=${1:-main}
    [[ "$ref" == main ]]
    git clone --depth=1 --branch "$ref" https://github.com/carmanspb/scribbler.git fork
fi
git -C fork rev-parse HEAD | tee scribbler-revision.txt
if [[ "${SCRIBBLER_GENUINE:-false}" == true ]]; then
    test -f fork/tools/k2-wch/stock_controllers.py
fi
echo 'dc3c54c1d3ecbe3210592624802c8987e07cf69b1ba8a802877c39febebffe8d  fork/firmware/unit-boot/cfs.bin' | sha256sum -c -
SCRIBBLER_WORK="$PWD/arm" JOBS=3 bash fork/build.sh k2-arm
cp arm/build-arm/qemu-system-arm qemu
./qemu --version
# These helpers depend only on the resolved fork and solo.c.
src=$(dirname "$(realpath "$0")")
arm-linux-gnueabihf-as fork/tools/k2-kernel/entry.S -o entry.o
arm-linux-gnueabihf-objcopy -O binary entry.o stub
arm=./fork/qemu/hw/arm
cc -O2 -DT113_RS485_TEST -I "$arm" fork/tools/k2-klipper/bus.c "$arm/creality_cfs.c" "$arm/creality_nano.c" -lm -o bus
cc -O2 -DT113_RS485_TEST -I "$arm" "$src/solo.c" "$arm/creality_cfs.c" "$arm/creality_nano.c" -lm -o solo
targets=(qemu stub bus solo scribbler-revision.txt)
if [[ "${SCRIBBLER_GENUINE:-false}" == true ]]; then
    SCRIBBLER_WORK="$PWD/arm" JOBS=3 bash fork/build.sh wch-app
    cp arm/build-rv32/qemu-system-riscv32 qemu-rv32
    ./qemu-rv32 --version
    targets+=(qemu-rv32)
fi
tar czf emulator.tgz "${targets[@]}" fork/{firmware/unit-boot/cfs.bin,build.sh,LICENSE,patches,qemu,tools/k2-*,host/core/src}
