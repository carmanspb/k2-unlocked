# System services

K2 Unlocked uses a set of OpenRC services to connect the Linux platform, printer hardware and applications. OpenRC starts each service as soon as its [dependencies](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/services-overview.md) are ready.

| Service | What it does |
| --- | --- |
| [k2-bootsplash](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-bootsplash.md) | Plays the startup animation and hands the display over to the touchscreen. |
| [k2-system](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-system.md) | Applies hardware and network settings, manages USB drives and lets the touchscreen control services and install [software updates](../../guides/05-updates.md). |
| [k2-data-layout](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-data-layout.md) | Checks the printer’s storage and prepares the folders, permissions and links for configuration files, G-code and recordings. |
| [k2-boot-cleanup](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-boot-cleanup.md) | Clears a [one-time boot](../../get-k2-unlocked/02-install.md) request after use and restores the saved boot settings. |
| [k2-network](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-network.md) | Sets the printer’s hostname and prepares Ethernet and Wi-Fi settings before Linux brings up the network. |
| [k2-application-settings](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-application-settings.md) | Installs missing settings for the printer model and backs up configuration files before replacing them during updates. |
| [k2-ssh-prepare](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-network.md#ssh-startup) | Prepares the saved credentials and host keys for [SSH](../../guides/06-ssh.md) when the SSH server starts. |
| [k2-print-watch](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-print-watch.md) | Checks for [bed debris, failed prints and extrusion problems](../03-touchscreen/29-touchscreen-print-watch-settings.md) using camera images and CFS sensor data. |
| [k2-timelapse](https://github.com/carmanspb/k2-unlocked-platform-services/blob/develop/docs/k2-timelapse.md) | Captures frames during a print and assembles them into a [time-lapse video](../11-timelapse/overview.md). |

## Service settings

The main service settings are in `config/k2-unlocked-services/`, alongside your printer configuration. Open **Configuration Files** in [Fluidd](../07-fluidd/overview.md) or **Config Files** in [Mainsail](../08-mainsail/overview.md), then open the `k2-unlocked-services` folder to edit them.

| File | Settings |
| --- | --- |
| `camera.cfg` | Camera resolution and frame rate |
| `creality-bridge.cfg` | Creality Print and Creality Cloud connections |
| `print-watch.cfg` | Detection thresholds and monitoring intervals |
| `timelapse.cfg` | Capture intervals, playback speed and storage limits |
| `touchscreen.cfg` | Touchscreen display and interface settings |

Some changes take effect when the corresponding service restarts. Keep these files separate from the Klipper settings in `printer.cfg`.
