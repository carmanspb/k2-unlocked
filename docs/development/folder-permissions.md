# K2 Unlocked folder permissions

Target directory ownership and modes for the firmware image and startup
provisioning. Modes are octal and apply to directories. Service and group
names are resolved from the installed image. All absolute paths in the tables
refer to the printer filesystem. The [firmware assembly layout](firmware-assembly-layout.md)
defines the paths and symlink targets.

## Firmware image

| Directory | Owner and group | Mode | Access |
| --- | --- | --- | --- |
| `/root` | `root:root` | `0700` | Root SSH home |
| `/etc/k2-unlocked`, `/etc/k2-unlocked/defaults` | `root:root` | `0755` | Root manages shipped settings and image metadata |
| `/usr/lib/k2-unlocked`, `/usr/libexec/k2-unlocked` | `root:root` | `0755` | Services read installed applications and helpers |
| `/var/www`, `/var/www/fluidd`, `/var/www/mainsail` | `root:root` | `0755` | nginx reads the static web assets |

## Persistent storage

| Directory | Owner and group | Mode | Access |
| --- | --- | --- | --- |
| `/mnt/UDISK/.k2-unlocked` | `root:moonraker` | `0751` | Moonraker reads the managed root; other services traverse to their assigned directories |
| `/mnt/UDISK/.k2-unlocked/printer_data` | `moonraker:moonraker` | `0755` | Services traverse to application data |
| `/mnt/UDISK/.k2-unlocked/printer_data/config` | `moonraker:k2-config` | `2770` | Klipper and Moonraker settings and web editor access |
| `k2-unlocked-services` under `config/` | `root:k2-config` | `2770` | Native service settings remain editable by config editors |
| `/mnt/UDISK/.k2-unlocked/printer_data/config/backups` | `root:k2-config` | `3770` | Root creates archives and Klipper and Moonraker write config backups. The sticky bit protects files from removal by other service accounts |
| `/mnt/UDISK/.k2-unlocked/printer_data/config/backups/*.tar.gz` | `root:k2-config` | `0640` | Moonraker reads the archives through the shared group |
| `/mnt/UDISK/.k2-unlocked/printer_data/upload-tmp` | `moonraker:k2-config` | `2770` | Moonraker stages uploads on the config filesystem |
| `/mnt/UDISK/.k2-unlocked/printer_data/database` | `moonraker:moonraker` | `0700` | Moonraker owns its database |
| `/mnt/UDISK/.k2-unlocked/printer_data/state` | `klipper:klipper` | `0700` | Klipper writes filament-box state |
| `/mnt/UDISK/printer_data/gcodes` | `root:klipper` | `2775` | Moonraker writes uploads. Klipper reads print files |
| Existing subdirectories under `gcodes/`, including `.thumbs/` | Existing owner, `klipper` group | Add group `rwx` and setgid | Moonraker writes files and creates or deletes entries |
| Existing generated image files in `.thumbs/` | Existing owner, `klipper` group | Add group `rw` | Moonraker regenerates previews |
| `/mnt/UDISK/printer_data/timelapse` | `root:moonraker` | `2775` | The recorder publishes MP4 files and Moonraker serves them |
| `/mnt/UDISK/.k2-unlocked/cache` | `root:root` | `0755` | Parent directory for application caches |
| `/mnt/UDISK/.k2-unlocked/cache/touchscreen` | `touchscreen:touchscreen` | `0750` | Touchscreen writes generated screen resources and material catalogue data |
| `/mnt/UDISK/.k2-unlocked/cache/touchscreen/thumbnails` | `touchscreen:touchscreen` | `0750` | Touchscreen reads and writes thumbnails |
| `/mnt/UDISK/.k2-unlocked/scratch` | `root:root` | `0755` | Services traverse to their scratch directories |
| `/mnt/UDISK/.k2-unlocked/scratch/creality-bridge` | `creality-bridge:creality-bridge` | `0700` | Creality Bridge stages LAN uploads, Cloud downloads and decoded G-code, and Cloud timelapse uploads |
| `/mnt/UDISK/.k2-unlocked/scratch/nginx` | `nginx:nginx` | `0700` | nginx workers write temporary request and proxy data |
| `/mnt/UDISK/.k2-unlocked/scratch/timelapse` | `moonraker:moonraker` | `0700` | The recorder stores compressed frames and temporary MP4 files |
| `/mnt/UDISK/.k2-unlocked/update`, `/mnt/UDISK/.k2-unlocked/update/pending` | `root:root` | `0700` | Root-owned updater state and staging |
| `/mnt/UDISK/.k2-unlocked/system` | `root:root` | `0755` | Services traverse to authorized state directories |
| `/mnt/UDISK/.k2-unlocked/system/platform` | `root:root` | `0755` | Root manages platform state and the web selection link |
| `/mnt/UDISK/.k2-unlocked/system/platform/touchscreen` | `touchscreen:touchscreen` | `0700` | OpenRC prepares the directory so the backend can create and replace `setup.json` |
| `/mnt/UDISK/.k2-unlocked/system/platform/network`, `/mnt/UDISK/.k2-unlocked/system/platform/wifi`, `/mnt/UDISK/.k2-unlocked/system/platform/private` | `root:root` | `0700` | Root owns network provisioning and SSH credentials |
| `/mnt/UDISK/.k2-unlocked/system/creality-bridge-state` | `creality-bridge:creality-bridge` | `0700` | Creality Bridge owns its credentials and saved state |

The touchscreen backend owns `system/platform/touchscreen/setup.json` under
`/mnt/UDISK/.k2-unlocked/`. The file uses `touchscreen:touchscreen` and mode
`0600`. The backend writes a temporary file in the same directory and
atomically replaces the previous record.

The assembled `k2-data-layout` manifest provisions the Bridge state and scratch
directories when the Bridge application is selected. On each boot or explicit
Data Layout restart, it recreates missing directories and repairs their owners
and modes after verifying a writable UDISK mount. Bridge manages temporary-file
cleanup and staging limits; Data Layout preserves directory contents. See the
[scratch storage lifecycle](firmware-assembly-layout.md#runtime-paths).

When rolling back to firmware that requires mode `0750` for `config/backups`,
restore that mode on the shared UDISK directory before booting the older
image. Older Moonraker builds look beside `moonraker.conf` for their recovery
copy. If recovery is needed on that build, copy `.moonraker.conf.bkp` from
`config/backups/` to `config/`.

During image assembly, add `klipper`, `moonraker`, `camera`, `touchscreen`
and `creality-bridge` to the `k2-config` group. These accounts need group
search permission on both shared configuration parents before they can
open their component settings. Add `moonraker` to the `klipper` group for
the Klipper socket and shared G-code access.

## Runtime storage

| Directory | Owner and group | Mode | Access |
| --- | --- | --- | --- |
| `/run/k2-unlocked`, `/run/k2-unlocked/storage`, `/run/k2-unlocked/web`, `/var/log/k2-unlocked` | `root:root` | `0755` | Platform creates runtime parents and publishes the web link |
| `/run/k2-hardware-bus` | `klipper:klipper` | `0700` | Private native bus socket, lease journal, and service PID |
| `/run/k2-unlocked/klipper` | `klipper:klipper` | `0750` | Klipper owns the socket directory. Moonraker uses its `klipper` group membership |
| `/run/k2-unlocked/moonraker` | `moonraker:moonraker` | `0750` | Moonraker owns its runtime socket directory |
| `/run/k2-unlocked/touchscreen` | `touchscreen:touchscreen` | `0750` | Touchscreen frontend and backend share the socket directory |
| `/run/k2-unlocked/ssh` | `root:root` | `0700` | Root prepares SSH credentials |
| `/mnt/UDISK/.k2-unlocked/printer_data/logs/klipper` | `klipper:klipper` | `0750` | Klipper log directory |
| `/mnt/UDISK/.k2-unlocked/printer_data/logs/hardware-bus` | `klipper:klipper` | `0750` | Hardware Bus summary log directory |
| `/mnt/UDISK/.k2-unlocked/printer_data/logs/moonraker` | `moonraker:moonraker` | `0750` | Moonraker log directory |
| `/var/log/k2-unlocked/creality-bridge` | `creality-bridge:creality-bridge` | `0750` | Creality Bridge log directory |

For a linked directory, apply its mode to the resolved target. Provision
persistent directories after mounting UDISK and recreate runtime directories
before starting their services. The setgid bit in `2770` and
`2775` makes newly created entries inherit the directory group.

Data Layout repairs the shared G-code and timelapse roots at each boot.
The assembled G-code tree rule also repairs access to existing subdirectories
and generated image files in `.thumbs` directories. It preserves owners and
other permission bits on those descendants, and never changes ordinary G-code
files, follows symlinks, changes multiply-linked thumbnail files, or crosses
to another filesystem. Timelapse repair remains directory-only.

The `k2-data-layout` APK contains the binary and both layout manifests.
Updating this package requires a reboot so the new permissions take effect.
