#!/bin/bash
set -euo pipefail
src=$(dirname "$(realpath "$0")")
if [[ -f installed.tar ]]; then
    mkdir root
    tar --no-same-owner -xf installed.tar -C root ./bin ./lib ./etc ./sbin ./usr/lib --wildcards './usr/bin/python3*'
    if tar -tf installed.tar ./usr/sbin/k2-hardware-bus >/dev/null 2>&1; then
        tar --no-same-owner -xf installed.tar -C root ./usr/sbin/k2-hardware-bus
    fi
    ln -s root upper
else
    debugfs -R 'dump /base.squashfs base.squashfs' rootfs.ext4
    debugfs -R 'dump /writable.ext4 writable.ext4' rootfs.ext4
    debugfs -R 'rdump /upper .' writable.ext4 2>debugfs.log
    unsquashfs -no-progress -processors 2 -d root base.squashfs bin lib etc sbin usr/lib usr/bin/python3 'usr/bin/python3.*' usr/sbin/k2-hardware-bus
    cp -a upper/usr/lib/k2-unlocked/klipper/. root/usr/lib/k2-unlocked/klipper/
    cp -a upper/etc/k2-unlocked root/etc/
    for path in usr/sbin/k2-hardware-bus etc/init.d/k2-hardware-bus; do
        if [[ -e "upper/$path" ]]; then
            mkdir -p "root/$(dirname "$path")"
            cp -a "upper/$path" "root/$path"
        fi
    done
fi
mkdir -p root/{dev,sys,proc}
mkdir -p root/tools/probe
cp "$src/init" root/
cp "$src/smoke.py" "$src/exercise.py" "$src/topology.py" "$src/guest_runtime.py" "$src/bus_faults.py" "$src/fault_exercise.py" "$src/measured_mesh.py" "$src/refill_case.py" root/tools/probe/
cp -a "$src/fixtures" root/tools/probe/
cp fork/tools/k2-klipper/run.py root/tools/probe/
