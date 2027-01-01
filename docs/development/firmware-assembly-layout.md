# Firmware assembly layout

The [software distribution architecture](../distribution%20and%20updates/distribution.md#firmware-assembly)
defines the target APK-based assembly contract, including package ownership
and repository provisioning.

This is the initial target layout for K2 Unlocked. All absolute paths below are
on the printer. The selected firmware root filesystem contains Alpine, the
applications and their dependencies. The matching kernel and model-specific
device tree boot from the same slot's kernel partition. Kernel modules stay in
the root filesystem under `/lib/modules/<kernel-release>/`. The board's factory
identity and calibration stored outside the firmware slots are preserved in place.

## Selected firmware filesystem

```text
/
├── root/                            # Root's SSH home in this firmware slot
│   ├── .profile
│   ├── printer_data -> /mnt/UDISK/.k2-unlocked/printer_data
│   ├── klipper -> /usr/lib/k2-unlocked/klipper
│   ├── moonraker -> /usr/lib/k2-unlocked/moonraker
│   ├── touchscreen -> /usr/lib/k2-unlocked/touchscreen
│   ├── camera -> /usr/lib/k2-unlocked/camera
│   ├── creality-bridge -> /usr/lib/k2-unlocked/creality-bridge
│   ├── fluidd -> /var/www/fluidd
│   └── mainsail -> /var/www/mainsail
├── lib/modules/<kernel-release>/    # Modules that match the slot's kernel
├── etc/
│   ├── init.d/                      # OpenRC definitions
│   │   ├── k2-bootsplash
│   │   ├── k2-boot-cleanup
│   │   ├── k2-data-layout
│   │   ├── k2-network
│   │   ├── k2-ssh-prepare
│   │   ├── k2-hardware-bus
│   │   ├── k2-klipper
│   │   ├── k2-moonraker
│   │   ├── k2-touchscreen
│   │   ├── k2-touchscreen-backend
│   │   ├── k2-camera
│   │   ├── k2-creality-bridge
│   │   ├── k2-print-watch
│   │   ├── k2-timelapse
│   │   ├── nginx
│   │   └── [packaged device, network, time and logging services]
│   ├── conf.d/                      # Service launch settings
│   ├── group                        # Service group membership set during assembly
│   ├── nginx/                       # Web roots and API and camera proxy rules
│   └── k2-unlocked/                 # Immutable defaults and image metadata
│       └── hardware-bus/
│           ├── recovery-v1.conf     # Native recovery policy
│           └── readiness-v1.conf    # Native readiness policy
├── usr/
│   ├── bin/                         # Python, FFmpeg and administration tools
│   │   └── k2-logs                  # SSH log collector
│   ├── sbin/                        # Dropbear, nginx and system daemons
│   │   └── k2-hardware-bus           # Native RS-485 transport
│   ├── lib/
│   │   ├── [packaged shared libraries]
│   │   └── k2-unlocked/
│   │       ├── klipper/
│   │       ├── moonraker/
│   │       ├── touchscreen/
│   │       ├── camera/
│   │       ├── creality-bridge/
│   │       ├── print-watch/
│   │       └── venvs/
│   │           ├── klipper/         # Includes Cartographer requirements
│   │           └── moonraker/
│   └── libexec/k2-unlocked/
│       ├── storage-activate
│       ├── state-check
│       ├── ssh-prepare
│       └── service-control
├── var/
│   └── www/
│       ├── fluidd/                  # Built website and its config.json
│       └── mainsail/                # Built website and its config.json
├── dev/                             # Runtime device nodes
├── proc/                            # Kernel process information
├── sys/                             # Kernel device interfaces
└── mnt/UDISK/                       # Existing shared persistent partition
```

Platform supplies Alpine and board support. The firmware assembler selects
the K2 services, including the splash and one-time boot cleanup, from the
Platform Services package. Developer Boot has its own local assembler and
startup services.

For APK-managed firmware, the signed Package Feed supplies the
`k2-unlocked-hardware-bus` native executable and the `k2-hardware-bus`
Platform Services package (OpenRC definition and recovery policy).
The assembler verifies that both are present in the signed package
inventory, the ARM executable and Klipper adapter files are installed,
and Klipper requires the Hardware Bus service. The Data Layout service
provisions the persistent log directory. Historical feeds without the
pair remain supported; incomplete pairs are rejected.

Assembly installs application runtimes under `/usr/lib/k2-unlocked/` and
static websites under `/var/www/`. These files update and roll back with the
firmware slot. OpenRC launches the applications from their installed paths,
and nginx serves `/var/www/fluidd/` and `/var/www/mainsail/`.

SSH lands in the firmware's `/root`. Assembly creates the shortcuts shown
above for the applications it includes. OpenRC and nginx use the actual
installation paths and the permissions of their service accounts. Root's
password hash and Dropbear host key are initialized in protected UDISK storage
on first boot. Each printer generates its own host key and starts with the
predefined root password. Later boots and updates keep the saved key and any
password change.
Use `~/printer_data/` for files that must survive a firmware upgrade.

## Persistent storage

```text
/mnt/UDISK/
├── printer_data/                    # Preserve existing Creality and user data
│   ├── config/
│   ├── database/
│   ├── gcodes/                      # Shared G-code files
│   ├── timelapse/                   # Shared finished timelapses
│   ├── logs/
│   ├── comms/
│   ├── certs/
│   └── [all other existing contents]
├── [other existing Creality and user directories]
└── .k2-unlocked/
    ├── timelapse.enabled           # Present when recording is enabled
    ├── printer_data/
    │   ├── config/
    │   │   ├── printer.cfg         # Klipper profile and saved calibration
    │   │   ├── moonraker.conf      # Moonraker settings
    │   │   ├── *.cfg               # Klipper includes and local overrides
    │   │   ├── backups/            # Downloadable .tar.gz archives
    │   │   └── k2-unlocked-services/
    │   │       ├── touchscreen.cfg
    │   │       ├── touchscreen-preferences.cfg
    │   │       ├── camera.cfg
    │   │       ├── creality-bridge.cfg
    │   │       ├── print-watch.cfg
    │   │       └── timelapse.cfg
    │   ├── upload-tmp/            # Moonraker upload staging on UDISK
    │   ├── database/moonraker-sql.db # Moonraker-owned state outside config/
    │   ├── state/
    │   │   └── filament_box.json    # Persistent filament box state
    │   ├── gcodes -> /mnt/UDISK/printer_data/gcodes
    │   ├── timelapse -> /mnt/UDISK/printer_data/timelapse
    │   └── logs/
    │       ├── hardware-bus/k2-hardware-bus.log
    │       ├── klipper/klippy.log
    │       └── moonraker/moonraker.log
    ├── cache/
    │   └── touchscreen/
    │       └── thumbnails/          # Generated file-list and print previews
    ├── scratch/
    │   ├── creality-bridge/          # LAN uploads and Cloud transfer staging
    │   ├── nginx/                    # Upload and proxy buffer spill files
    │   └── timelapse/                # Capture frames and intermediate renders
    ├── update                     # Restricted update state
    └── system/
        ├── platform/
        │   ├── hostname
        │   ├── network/             # Interface settings
        │   ├── touchscreen/
        │   │   └── setup.json       # Initial setup completion
        │   ├── wifi/                # Restricted Wi-Fi provisioning, when used
        │   ├── web-current -> /var/www/fluidd or /var/www/mainsail
        │   └── private/
        │       ├── root-password.sha512
        │       └── dropbear_ed25519_host_key
        └── creality-bridge-state/  # Restricted Cloud credentials and state
```

Installation and provisioning preserve existing Creality and user directories,
including the shared media directories and their contents. The K2 Unlocked
layout links to those media directories. Data Layout repairs the shared G-code
and timelapse root permissions on each boot, including existing G-code
subdirectories and generated thumbnail access. Ordinary G-code and recording
files remain unchanged. See [folder permissions](folder-permissions.md)
for the exact ownership and access rules.
Verify that Moonraker can upload, read and delete files in the shared library.
Use a targeted bind mount if a consumer requires a mounted directory.
Keep the Creality configuration, database, certificates and stock overlay
separate from the K2 Unlocked runtime. Follow the
[OTA preservation rules](ota-package-preparation.md#what-must-be-preserved)
for slot writes, provisioning and migrations.

### Configuration paths

Assembly bundles editable defaults under `/etc/k2-unlocked/defaults/`.

| Bundled default or profile | Destination under `printer_data/config/` |
| --- | --- |
| Selected profile in `klipper/models/` | `printer.cfg` |
| Shared files in `klipper/` | Directly in `config/`, with their original filenames |
| `moonraker/moonraker.conf` | `moonraker.conf` |
| `camera/{model}.cfg` | `k2-unlocked-services/camera.cfg` |
| `touchscreen/touchscreen.cfg` | `k2-unlocked-services/touchscreen.cfg` |
| `creality-bridge/creality-bridge.cfg` | `k2-unlocked-services/creality-bridge.cfg` |
| `timelapse/timelapse.cfg` | `k2-unlocked-services/timelapse.cfg` |
| `print-watch/print-watch.cfg` | `k2-unlocked-services/print-watch.cfg` |

The touchscreen backend writes an editable `[preferences]` section in
`touchscreen-preferences.cfg`. Generated `screen-resources.json` and cached
images keep their existing names.

Native service configs share the flat `k2-unlocked-services/` directory.
Application Settings selects `K2Plus.cfg` or `K2Pro.cfg` for the printer and
installs it as `camera.cfg`. The camera reads the `[camera]` section at startup.
Old camera JSON files are ignored. Preserve the existing backup and move
procedure for the touchscreen and Creality Bridge.

| Component | Configuration |
| --- | --- |
| Klipper | Pass `/mnt/UDISK/.k2-unlocked/printer_data/config/printer.cfg` as the startup argument. |
| Moonraker | Set the data directory with `-d /mnt/UDISK/.k2-unlocked/printer_data`. Pass `/mnt/UDISK/.k2-unlocked/printer_data/config/moonraker.conf` with `-c`. |
| Touchscreen | Read `touchscreen.cfg` and `touchscreen-preferences.cfg` from `printer_data/config/k2-unlocked-services/`. |
| Fluidd and Mainsail | Serve each app's `config.json` beside its website files. Browser preferences stay with the browser. |
| Camera | Pass `/mnt/UDISK/.k2-unlocked/printer_data/config/k2-unlocked-services/camera.cfg` to the service. |
| Creality Bridge | Pass `/mnt/UDISK/.k2-unlocked/printer_data/config/k2-unlocked-services/creality-bridge.cfg` to the service. |
| Timelapse | Read `printer_data/config/k2-unlocked-services/timelapse.cfg` at startup. K2 System stores the recording switch separately. |
| Print Watch | Pass `/mnt/UDISK/.k2-unlocked/printer_data/config/k2-unlocked-services/print-watch.cfg` to the service. |

Component packages install defaults under `/etc/k2-unlocked/defaults/`.
Provisioning selects
the model template and installs the live settings at the paths above. On
upgrade, the settings service archives the previous `config/printer/` tree and
moves its files into the flat layout before applying new defaults. Fluidd and
Mainsail each keep their own `config.json` beside their
website files. Their preferences stay in the browser.

Over SSH, open `~/printer_data/config/`. In Fluidd or Mainsail, open the
configuration file browser backed by Moonraker's `config` root. Verify that both
interfaces can edit the documented file types and that Moonraker's file access
keeps restricted storage outside the configuration browser.

Use absolute paths in service launch settings. Seed missing files from the image
defaults while preserving existing settings. Keep Wi-Fi and SSH credentials and application-managed
state in their dedicated storage paths.

For first Cloud registration, place one exported `.tk` file beside `creality-bridge.cfg`
in `printer_data/config/k2-unlocked-services/`. Run Bridge with `-register` as
the service account and remove the exported key after success. Startup provisioning
does not register the bridge. Keep the key out of logs and configuration backups.
Bridge reuses the issued credentials in
`/mnt/UDISK/.k2-unlocked/system/creality-bridge-state/cloud-credentials.json`.

## Runtime paths

```text
/run/k2-unlocked/                    # RAM-backed, recreated at boot
├── storage/                         # Validated persistent-storage handoff
├── klipper/
│   └── klippy.sock                  # Klipper–Moonraker connection
├── moonraker/
│   └── moonraker.sock
├── touchscreen/
│   └── screen.sock                  # Local touchscreen frontend–backend connection
├── [other service sockets and PID files]
├── ssh/                             # Temporary SSH preparation files
└── web/current -> /var/www/fluidd or /var/www/mainsail

/run/k2-hardware-bus/                # Private native service runtime
├── control.sock                     # Klipper–Hardware Bus local IPC
├── control.sock.lease               # Wire uncertainty journal
└── daemon.pid

/var/log/                            # Bounded RAM-backed logs
├── messages                        # System and tagged application logs
├── nginx-access.log                # HTTP access records
└── rc.log                          # OpenRC startup output

/tmp/                                # Bounded RAM-backed temporary files
```

On first boot, create the persistent `system/platform/web-current` symlink
with `/var/www/fluidd` as its default target. Keep the existing symlink on
an initialized printer, including during firmware upgrades.
Before starting nginx, read the persistent link and create
`/run/k2-unlocked/web/current` pointing directly to the selected web root.
Accept only `/var/www/fluidd` or `/var/www/mainsail` and refresh the runtime
link when the selection changes. nginx serves the runtime link on port 80.
Ports 4408 and 4409 continue to serve the two fixed web roots.

nginx puts request-body and proxy spill files in
`/mnt/UDISK/.k2-unlocked/scratch/nginx/`. The timelapse service writes
capture frames and intermediate renders under
`/mnt/UDISK/.k2-unlocked/scratch/timelapse/`. Finished recordings go to
the shared `/mnt/UDISK/printer_data/timelapse/` directory.
Startup prepares the scratch directories after UDISK mounts, with write
access for their respective service accounts. The services bound scratch
use, clean up stale temporary files, and keep scratch outside the web file
browsers and backups. Assembly verifies the upload path with a large file.

Creality Bridge stages LAN uploads, Cloud downloads and decoded G-code, and
Cloud timelapse uploads in `/mnt/UDISK/.k2-unlocked/scratch/creality-bridge/`.
The assembled `k2-data-layout` manifest includes this directory when the Bridge
application is selected. After verifying a writable UDISK mount, Data Layout
creates missing directories and repairs ownership and permissions before
Bridge starts. It repeats this repair at each boot or explicit Data Layout
restart; it does not continuously watch for deleted directories.

Bridge holds an exclusive process lock on its staging directory, removes its
abandoned staging files at startup, and deletes temporary files after transfer
completion or failure. Aggregate staging reservations are limited to 768 MiB,
with 16 MiB of free disk space retained. This temporary data lives on UDISK
instead of the RAM-backed `/tmp`. Credentials and registration state remain
in `system/creality-bridge-state/`.

The `[bridge] temporary_directory` setting selects the staging root. Existing
configurations without it use `tmp/` under the Bridge state directory. An
explicit `[lan] upload_directory` overrides LAN staging only. See the
[Data Layout contract](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-data-layout.md)
for provisioning and the
[Bridge configuration](https://github.com/carmanspb/k2-unlocked-creality-bridge/blob/develop/docs/configuration.md)
for storage settings.

Platform owns the top-level runtime and log directories. Klipper,
Hardware Bus, and Moonraker write to their service-owned directories under
`/mnt/UDISK/.k2-unlocked/printer_data/logs/` and rotate at midnight.
Klipper and Hardware Bus keep five backups; Moonraker keeps two. Hardware
Bus caps each summary file at 1 MiB and does not write raw frame traces by
default. The support collector includes the dedicated Hardware Bus log group
and its retained rotations. Moonraker exposes Klipper, Hardware Bus, and Moonraker summary logs
for browsing and download. The Hardware Bus summary is readable by the
Klipper group (mode `0640`); Moonraker belongs to that group. Camera, Creality Bridge, Print Watch,
Timelapse, K2 System, and both touchscreen processes send tagged output to
the RAM-backed system log. BusyBox rotates `messages` and
`nginx-access.log` at 128 KiB with two backups per file. Use the bundled
collector to [collect printer logs over SSH](collect-printer-logs.md).

Klipper and Moonraker also own their socket directories. Assembly
adds the Moonraker account to the Klipper group in `/etc/group` so it can
connect to `klippy.sock`. Startup uses the shipped group membership.
The Moonraker service passes its own runtime socket path explicitly.
OpenRC supervises the touchscreen frontend and backend as separate services.
Enabling `k2-touchscreen` starts its backend dependency. Both use the
`touchscreen` account and share its private runtime socket. The frontend uses
the packaged launcher in managed mode. OpenRC passes
`--config /mnt/UDISK/.k2-unlocked/printer_data/config/k2-unlocked-services/touchscreen.cfg`
to both processes. Managed startup uses that exact path and exits if the
file cannot be loaded. The assembled touchscreen receives its live settings
from UDISK and ships the generic defaults under `/etc/k2-unlocked/defaults/`.
OpenRC starts Hardware Bus before Klipper through its `need` dependency.
Hardware Bus runs under the Klipper account, owns `/dev/ttyS5`, and exposes
a private Unix socket at `/run/k2-hardware-bus/control.sock`. Klipper and
Hardware Bus use the normal Linux scheduling class at nice −5 and are not
pinned to one core. Moonraker starts independently and uses the existing
service control API for coordinated idle restarts. Preferences are stored
alongside the selected config. Provision framebuffer and input access for the touchscreen account.

The backend records initial setup in
`/mnt/UDISK/.k2-unlocked/system/platform/touchscreen/setup.json`.
OpenRC prepares the [private directory](folder-permissions.md) on UDISK and
sets `K2_SETUP_STATE` to this path. The backend writes `setup_version` (currently
`1`) and a boolean `completed`. Finishing setup sets it to true. Choosing
**Restart setup** sets it to false.

If the file is missing, the backend imports an explicit
`first_run_complete = true` from `touchscreen-preferences.cfg` when available.
Without a completion record, or if the record is invalid, the wizard opens.

The K2 Unlocked touchscreen configuration sets
`cache_dir = /mnt/UDISK/.k2-unlocked/cache/touchscreen` in the `[screen]`
section of `touchscreen.cfg`. The assembled layout grants the
`touchscreen` account write access before the backend starts. The backend
writes generated screen resources and material catalogue data in this
directory and stores generated thumbnails in its `thumbnails/` subdirectory.
Relative values resolve against the configuration file's directory. If
`cache_dir` is absent or blank, the backend uses the existing
`native-screen-cache/` directory beside the configuration file.

The cache holds generated file-list and print-preview thumbnails. It persists
across reboots and the backend regenerates missing entries on demand. It sits outside the configuration
editor and configuration backup scope. Original G-code and source images
remain in their existing locations.

K2 Unlocked does not seed or require `cfs_startup_read`, `cfs_insertion_read`,
or `cfs_auto_refill` in `touchscreen-preferences.cfg`. The native driver owns
those settings. For OpenKlipper compatibility, the touchscreen can read
existing values when supplied. Missing or empty values do not delay startup
or opt into legacy RFID reading or auto refill.

## Network startup and package updates

Firmware assembly orders Alpine networking after `k2-network` without a hard
runtime dependency. Before starting interfaces, its `start_pre` hook calls the
Platform's `network-ready` guard. The guard requires successful preparation and
a protected, parseable runtime interface profile. Assembly rejects a Platform
archive that does not supply the executable guard.

Startup ordering does not request a networking restart when network preparation
is restarted. Package Feed keeps `k2-network` reboot-required without an
automatic restart trigger. K2 System retains its own restart trigger; its
relationship with preparation must also be ordering-only, as defined by
Platform Services. Explicitly restarting Alpine networking remains disruptive.

## Network ports

### Printer listeners

| Port | Protocol | Service or purpose | Access |
| --- | --- | --- | --- |
| 22 | TCP | Dropbear SSH | LAN |
| 80 | TCP / HTTP | nginx serves the selected default Fluidd or Mainsail interface, API proxies and Creality Print HTTP routes | LAN |
| 443 | TCP / HTTPS | Optional nginx HTTPS | LAN, when configured |
| 4408 | TCP | Fluidd, available regardless of the default web interface | LAN |
| 4409 | TCP | Mainsail, available regardless of the default web interface | LAN |
| 7125 | TCP | Moonraker API | Loopback only |
| 1984 | TCP | Camera API, snapshots and WebSocket signaling | Loopback only, proxied by nginx |
| 5353 | UDP | Creality Print discovery | LAN, when enabled |
| 9999 | TCP / WebSocket | Creality Print status and controls through the bridge | LAN, when enabled |
| 8000 | TCP / HTTP | Creality Print camera signaling through the bridge | LAN, when enabled |
| 8555–8558 | UDP | Camera WebRTC media | Reachable by viewers |
| 8554 | TCP | Optional camera RTSP | Disabled by default |
| 17128 | TCP | Creality app media downloads through the bridge | Selected interface, when enabled |
| 8081 | TCP | Internal bridge HTTP listener behind nginx | Loopback only |

### Outbound connections and DHCP

| Destination or port flow | Protocol | Purpose |
| --- | --- | --- |
| 443 | TCP / HTTPS | Creality Cloud APIs |
| 1883 | TCP / MQTT | Creality Cloud plaintext transport |
| 8883 | TCP / MQTT over TLS | Alternative Creality Cloud transport. Live acceptance remains unverified. |
| 53 | UDP / TCP | DNS resolution |
| 123 | UDP | Network time synchronization |
| 68 → 67 (request), 67 → 68 (reply) | UDP | DHCP client and server exchange |

## Assembly and maintenance

See the [Platform Services overview](https://github.com/carmanspb/k2-unlocked-platform-services/blob/main/docs/services-overview.md) for startup and settings
provisioning, and [folder permissions](folder-permissions.md) for owners and modes.

1. **Platform base build.** Install shared dependencies, platform helpers and
   essential services. Reserve application directories for distribution assembly.
2. **Distribution assembly.** Select the required runtime files from each
   component release, install them with their dependencies and OpenRC
   definitions, and stage generic printer defaults in the image. Keep the
   source-to-destination rules in a separate definition per component. Use the
   layout above to review installed paths and the
   [repository ownership map](repository-layout.md) to find the upstream source.
   The slot carries the application runtimes, matching kernel modules, web
   clients, and dependencies needed for enabled features. Cartographer
   temperature calibration and faulty-region mesh interpolation use SciPy.
   Component definitions omit build-only files and unused bundled assets.
   Verify the assembled root filesystem fits the slot with usable headroom.
   Compare ext4 and SquashFS using the same assembled files when evaluating
   compression. For the firmware image, follow the
   [SquashFS packaging step](ota-package-preparation.md#squashfs-root-filesystem-payload)
   after staging and validating the full tree. A read-only root filesystem
   depends on the writable paths
   in the persistent and runtime layouts above.

Update the affected component definition and this guide when a change affects
file placement or ownership, services, persistent paths, ports or network access.
Keep individual release-asset file selections in the component definition.
Review this guide when preparing each distribution release.

### Installable firmware package

Developer Boot and assembled firmware use the same standalone Platform
installer and package format. Developer Boot omits the full printer-control
application set; the assembled image contains the selected application
runtimes and model defaults. The assembled SquashFS slot contains an immutable
compressed base and a slot-local writable ext4 overlay sized by the Platform
packer from actual outer filesystem free space. Replacing a slot replaces its
overlay; shared printer data on UDISK remains separate.

The [assembly procedure](../../packaging/README.md#assemble-a-squashfs-firmware-trial)
produces a ZIP containing `boot.img`, `rootfs.ext4`, `manifest.json`,
`k2-install.py`, `k2-switch.py`, `README.md`, and `licenses/` when built with
current Platform tools. The license collection
comes from the assembled root filesystem's `/usr/share/licenses/`.

Use `--boot-once` to install the inactive slot without changing the default,
then test the new firmware. Use `k2-switch.py --slot A` or `--slot B` to change the configured default
without reinstalling or rebooting, or `--install` to install and select the
inactive slot directly. The installer doesn't back up or restore the
overwritten inactive slot. The prior default remains available after a trial;
a slot switch does not undo shared-data changes.

For schema 2, install signed K2 packages offline and validate the merged
tree first. Split files by APK ownership during packing. Put the K2 payloads,
APK database and world file in the slot's writable layer. Leave Alpine,
kernel modules and shared dependencies in SquashFS. Package upgrades replace
the writable files in that slot. Keep system logs on tmpfs and persistent
Klipper, Hardware Bus, and Moonraker logs on UDISK.

### Signed maintenance updates and rollback

In Fluidd or Mainsail, open **Configuration Files → backups**. Open the
menu for a timestamped `.tar.gz` file and choose **Download**. Extract it
on your computer and copy any compatible settings you want to reuse.
Anyone who can read the printer configuration can also read these archives.

The archives live in `/mnt/UDISK/.k2-unlocked/printer_data/config/backups/`.
K2 Application Settings moves existing service archives from the former
`printer_data/backups/` directory. New archives exclude earlier backups,
registration keys (`.tk`) and Moonraker secrets files.

- **Package updates** keep the current setup. When a package replaces managed
  settings, K2 Application Settings archives the affected files. For example,
  a Moonraker settings change backs up `moonraker.conf`. See the
  [Platform Services contract](https://github.com/carmanspb/k2-unlocked-platform-services/blob/main/docs/k2-application-settings.md).
- **Full firmware upgrades** create and verify a `config-firmware-*.tar.gz`
  archive of printer and K2 service configurations before writing the
  K2 Unlocked slot. If the backup fails, the upgrade stops. After verifying
  the written slot, the updater merges saved calibration into the new printer
  profile and carries matching hardware include selections into the new
  `printer-overrides.cfg`. Matching Cartographer settings are also merged. New options keep their shipped defaults. Other
  custom override lines remain in the backup. The updater retains touchscreen
  preferences and leaves `setup.json` outside the configuration reset, so
  completed setup stays complete. Shared G-code and timelapse files stay in place.

The archive contains settings only. To return to a previous K2 Unlocked
release after replacing its slot, reinstall that release and restore
compatible settings manually. The manual `k2-install.py` workflow is separate.

### Assembly checks

SSH uses the slot's own `/root`. When migrating an installation with an
older UDISK-backed home, preserve the files from that home and retain the
existing password and host-key provisioning.

Distribution assembly installs the shortcuts and web assets and sets the nginx
web roots and web-selection targets. Camera and bridge launch settings use the
shared configuration directory. Fill the bridge template's model, MAC,
firmware version and LAN address from the printer before enabling it.
The bridge listens on loopback port 8081 for HTTP behind nginx and uses
the LAN address for discovery, status and camera signaling. It currently
imports a separate TK file from the restricted bridge state directory. The inline key and post-registration cleanup require bridge support.
Verify the installed paths, SSH login,
service-account access, and shared media access during firmware assembly testing.
