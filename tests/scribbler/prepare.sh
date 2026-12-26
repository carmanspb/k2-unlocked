#!/bin/bash
set -euo pipefail
src=$(dirname "$(realpath "$0")")
if [[ -f installed.tar ]]; then
    mkdir root
    tar --no-same-owner -xf installed.tar -C root ./bin ./lib ./etc ./sbin ./usr/lib --wildcards './usr/bin/python3*'
    ln -s root upper
else
    debugfs -R 'dump /base.squashfs base.squashfs' rootfs.ext4
    debugfs -R 'dump /writable.ext4 writable.ext4' rootfs.ext4
    debugfs -R 'rdump /upper .' writable.ext4 2>debugfs.log
    unsquashfs -no-progress -processors 2 -d root base.squashfs bin lib etc sbin usr/lib usr/bin/python3 'usr/bin/python3.*'
    cp -a upper/usr/lib/k2-unlocked/klipper/. root/usr/lib/k2-unlocked/klipper/
    cp -a upper/etc/k2-unlocked root/etc/
fi
mkdir -p root/{dev,sys,proc}
mkdir -p root/tools/probe
cp "$src/init" root/
cp "$src/exercise.py" "$src/topology.py" root/tools/probe/
cp -a "$src/fixtures" root/tools/probe/
cp fork/tools/k2-klipper/run.py root/tools/probe/
arm-linux-gnueabihf-as fork/tools/k2-kernel/entry.S -o entry.o
arm-linux-gnueabihf-objcopy -O binary entry.o stub
arm=./fork/qemu/hw/arm
cc -O2 -DT113_RS485_TEST -I "$arm" fork/tools/k2-klipper/bus.c "$arm/creality_cfs.c" "$arm/creality_nano.c" -lm -o bus
cc -O2 -DT113_RS485_TEST -I "$arm" "$src/solo.c" "$arm/creality_cfs.c" "$arm/creality_nano.c" -lm -o solo
