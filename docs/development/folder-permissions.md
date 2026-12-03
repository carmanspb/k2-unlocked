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
| `/mnt/UDISK/.k2-unlocked` | `root:root` | `0711` | Services traverse to their assigned directories |
| `/mnt/UDISK/.k2-unlocked/printer_data` | `root:root` | `0755` | Services traverse to application data |
| `/mnt/UDISK/.k2-unlocked/printer_data/config`, `/mnt/UDISK/.k2-unlocked/printer_data/config/printer` | `moonraker:k2-config` | `2770` | Shared configuration parents and web editor access |
| Component directories under `/mnt/UDISK/.k2-unlocked/printer_data/config/printer/` | `<service>:k2-config` | `2770` | The service and config editors can update live settings |
| `/mnt/UDISK/.k2-unlocked/printer_data/config/backups` | `root:k2-config` | `0750` | Root creates archives. Moonraker can serve them |
| `/mnt/UDISK/.k2-unlocked/printer_data/database` | `moonraker:moonraker` | `0700` | Moonraker owns its database |
| `/mnt/UDISK/.k2-unlocked/printer_data/state` | `klipper:klipper` | `0700` | Klipper writes filament-box state |
| `/mnt/UDISK/printer_data/gcodes` | `root:klipper` | `2775` | Moonraker writes uploads. Klipper reads print files |
| `/mnt/UDISK/printer_data/timelapse` | `root:moonraker` | `2775` | Moonraker writes and serves finished recordings |
| `/mnt/UDISK/.k2-unlocked/cache`, `/mnt/UDISK/.k2-unlocked/cache/touchscreen` | `root:root` | `0755` | Parent directories for the thumbnail cache |
| `/mnt/UDISK/.k2-unlocked/cache/touchscreen/thumbnails` | `touchscreen:touchscreen` | `0750` | Touchscreen reads and writes thumbnails |
| `/mnt/UDISK/.k2-unlocked/scratch` | `root:root` | `0755` | Services traverse to their scratch directories |
| `/mnt/UDISK/.k2-unlocked/scratch/nginx` | `nginx:nginx` | `0700` | nginx workers write temporary request and proxy data |
| `/mnt/UDISK/.k2-unlocked/scratch/timelapse` | `moonraker:moonraker` | `0700` | Moonraker writes timelapse frames and intermediate renders |
| `/mnt/UDISK/.k2-unlocked/update`, `/mnt/UDISK/.k2-unlocked/update/pending` | `root:root` | `0700` | Root-owned updater state and staging |
| `/mnt/UDISK/.k2-unlocked/system` | `root:root` | `0755` | Services traverse to authorized state directories |
| `/mnt/UDISK/.k2-unlocked/system/platform` | `root:root` | `0755` | Root manages platform state and the web selection link |
| `/mnt/UDISK/.k2-unlocked/system/platform/network`, `/mnt/UDISK/.k2-unlocked/system/platform/wifi`, `/mnt/UDISK/.k2-unlocked/system/platform/private` | `root:root` | `0700` | Root owns network provisioning and SSH credentials |
| `/mnt/UDISK/.k2-unlocked/system/creality-bridge-state` | `creality-bridge:creality-bridge` | `0700` | Creality Bridge owns its credentials and saved state |

During image assembly, add `klipper`, `moonraker`, `camera`, `touchscreen`
and `creality-bridge` to the `k2-config` group. These accounts need group
search permission on both shared configuration parents before they can
open their component settings. Add `moonraker` to the `klipper` group for
the Klipper socket and shared G-code access.

## Runtime storage

| Directory | Owner and group | Mode | Access |
| --- | --- | --- | --- |
| `/run/k2-unlocked`, `/run/k2-unlocked/storage`, `/run/k2-unlocked/web`, `/var/log/k2-unlocked` | `root:root` | `0755` | Platform creates runtime parents and publishes the web link |
| `/run/k2-unlocked/klipper` | `klipper:klipper` | `0750` | Klipper owns the socket directory. Moonraker uses its `klipper` group membership |
| `/run/k2-unlocked/moonraker` | `moonraker:moonraker` | `0750` | Moonraker owns its runtime socket directory |
| `/run/k2-unlocked/touchscreen` | `touchscreen:touchscreen` | `0750` | Touchscreen frontend and backend share the socket directory |
| `/run/k2-unlocked/ssh` | `root:root` | `0700` | Root prepares SSH credentials |
| `/var/log/k2-unlocked/klipper` | `klipper:klipper` | `0750` | Klipper log directory |
| `/var/log/k2-unlocked/moonraker` | `moonraker:moonraker` | `0750` | Moonraker log directory |
| `/var/log/k2-unlocked/touchscreen` | `touchscreen:touchscreen` | `0750` | Touchscreen frontend and backend log directory |
| `/var/log/k2-unlocked/camera` | `camera:camera` | `0750` | Camera log directory |
| `/var/log/k2-unlocked/creality-bridge` | `creality-bridge:creality-bridge` | `0750` | Creality Bridge log directory |

For a linked directory, apply its mode to the resolved target. Provision
persistent directories after mounting UDISK and recreate runtime directories
before starting their services. The setgid bit in `2770` and
`2775` makes newly created entries inherit the directory group. Apply changes
to shared stock media directories at the directory level, preserving existing
files and subdirectories.
