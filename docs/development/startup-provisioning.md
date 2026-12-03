# Startup provisioning for printer configuration

Start configuration provisioning after mounting and validating UDISK. The
[firmware assembly layout](firmware-assembly-layout.md) defines the installed
paths. The [folder permissions reference](folder-permissions.md) specifies
ownership and modes for the directories provisioned at startup.

## Install the settings

The image includes editable defaults in `/etc/k2-unlocked/defaults/printer/`.
Provisioning checks the factory model and board against the running device
tree, then selects the matching Klipper model template. Unsupported identities
stop provisioning before settings are installed.

| Bundled default under `printer/` | Destination under `printer_data/config/printer/` |
| --- | --- |
| Selected profile in `klipper/models/` | `klipper/printer.cfg` |
| Shared files in `klipper/` | `klipper/`, with their original filenames |
| `moonraker/moonraker.conf` | `moonraker/moonraker.conf` |
| `camera/camera.json` | `camera/camera.json` |
| `touchscreen/native-screen.cfg` | `touchscreen/native-screen.cfg` |
| `creality-bridge/bridge.json` | `creality-bridge/creality-bridge.json` |

Keep Klipper's relative includes beside `printer.cfg`. Verify the bundled
includes before installing settings. On ordinary restarts, keep the installed
settings and machine calibration. For updates, follow the
[OTA preparation guide](ota-package-preparation.md).

Keep application state outside the web-editable config tree. Klipper stores
CFS metadata in `printer_data/state/`, and Moonraker owns
`printer_data/database/`. The two web interfaces use Moonraker's
`printer_data/config/` root to present the component folders.

## Verify the image

Check that each service can read its installed config, that Moonraker can
write an upload to the shared G-code directory, and that Klipper can read that
upload. Check those paths using the service accounts on the booted image.
The folder permissions table records the target modes for the image.
