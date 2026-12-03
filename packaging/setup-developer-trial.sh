#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Install the assembled trial settings and start the application services.
set -eu

defaults=/etc/k2-unlocked/defaults/trial
data=/mnt/UDISK/.k2-unlocked/printer_data
config=$data/config

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

[ "$(id -u)" = 0 ] || fail 'Run as root on the assembled developer trial.'
[ -f /etc/k2-unlocked/minimal-linux ] || fail 'Developer trial marker is missing.'
rc-service k2-storage status >/dev/null && mountpoint -q /mnt/UDISK ||
    fail 'Start and verify the trial storage service before installing settings.'
[ -d "$data" ] && [ ! -L "$data" ] && [ -d "$config" ] && [ ! -L "$config" ] ||
    fail 'Expected the storage service to create printer_data/config.'
[ -s "$defaults/printer.cfg" ] || fail 'The assembled printer defaults are missing.'

# Check the entire set before exposing any defaults to the applications.
for source in "$defaults"/*; do
    target=$config/${source##*/}
    if [ -e "$target" ] || [ -L "$target" ]; then
        [ -f "$target" ] && [ ! -L "$target" ] && cmp -s "$source" "$target" ||
            fail "Existing setting differs: $target"
    fi
done
for source in "$defaults"/*; do
    target=$config/${source##*/}
    if [ ! -e "$target" ]; then
        install -m 0660 -o moonraker -g k2-config "$source" "$target"
    fi
done

id -Gn klipper | grep -qw dialout || addgroup klipper dialout
id -Gn camera | grep -qw video || addgroup camera video
id -Gn moonraker | grep -qw klipper || addgroup moonraker klipper

if [ ! -e "$data/.moonraker.uuid" ] && [ ! -L "$data/.moonraker.uuid" ]; then
    (umask 077; set -C; python3 -c 'import uuid; print(uuid.uuid4().hex)' >"$data/.moonraker.uuid")
    chown moonraker:moonraker "$data/.moonraker.uuid"
fi
if [ ! -e "$data/misc" ] && [ ! -L "$data/misc" ]; then
    install -d -m 0750 -o moonraker -g moonraker "$data/misc"
fi

klipper=/usr/lib/k2-unlocked/klipper
reference=/run/k2-unlocked/klipper-reference
if [ ! -d "$reference" ]; then
    mkdir -p "${reference%/*}"
    staged=$(mktemp -d "${reference%/*}/.klipper-reference.XXXXXX")
    trap 'rm -rf "$staged"' EXIT
    tar -xzf "${klipper%/*}/klipper-reference.tar.gz" -C "$staged"
    chmod 0755 "$staged"
    mv "$staged" "$reference"
    trap - EXIT
fi
for name in config docs; do
    [ -d "$reference/$name" ] || fail "Missing Klipper reference: $name"
    if [ -L "$klipper/$name" ]; then
        [ "$(readlink "$klipper/$name")" = "$reference/$name" ] ||
            fail "Unexpected Klipper reference link: $name"
    elif [ ! -e "$klipper/$name" ]; then
        ln -s "$reference/$name" "$klipper/$name"
    else
        fail "Existing path conflicts with Klipper reference: $name"
    fi
done

install -d -m 0755 /var/log/nginx /var/lib/nginx/logs
for service in k2-klipper k2-moonraker k2-camera nginx; do
    rc-service "$service" start
done
