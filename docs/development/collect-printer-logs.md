# Collect printer logs

Use `k2-logs` to capture evidence while investigating a K2 Unlocked issue.
Firmware assembly installs the collector at `/usr/bin/k2-logs` on the
printer. It reads the retained logs and streams one ZIP over an existing SSH
connection. The shell on your development PC saves the ZIP in the directory
where you run the command.

## Collect an archive

Run a command from your PC after you can connect to the printer over SSH.
Replace `PRINTER_HOST` with the printer's address or hostname. With no group
arguments, the collector includes every group.

```sh
ssh -T root@PRINTER_HOST k2-logs > k2-logs.zip
```

Pass one or more group names to narrow the collection. The following commands
collect Klipper and Moonraker together, or Camera and boot logs together.

```sh
ssh -T root@PRINTER_HOST k2-logs klipper moonraker > printing.zip
ssh -T root@PRINTER_HOST k2-logs camera boot > camera-boot.zip
ssh -T root@PRINTER_HOST k2-logs --help
```

Open `summary.txt` in the ZIP to confirm the requested groups, collection
time, and sources that failed to read. Use `unzip -t camera-boot.zip` to check
the archive after a transfer. If SSH disconnects before the command finishes,
run it again to replace the partial ZIP.

## Choose log groups

| Group | Sources |
| --- | --- |
| `boot` | Kernel messages, OpenRC startup output and service status, and saved boot reports when present. |
| `camera` | Camera service messages from syslog. |
| `creality-bridge` | Creality Bridge service messages and retained standalone logs from older builds. |
| `klipper` | Klipper's current log and retained rotations, including configuration text written by Klipper. |
| `moonraker` | Moonraker's current log and retained rotations, including configuration text written by Moonraker. |
| `network` | Tagged network, DHCP, and Wi-Fi messages. |
| `print-watch` | Print Watch service messages and saved JPEG/NV12 inputs, frame traces and summaries. Includes trial captures, exact bed-debris alerts and failed-print threshold crossings. |
| `ssh` | Dropbear messages and SSH startup logs when present. |
| `system` | Shared syslog and rotations, login records, and tagged logs from K2 System and supported OS services. |
| `timelapse` | Timelapse service messages. Finished recordings live in the printer's media directory. |
| `touchscreen` | Touchscreen UI and backend messages, plus retained standalone logs from older builds. |
| `update` | `K2-upgrade.log` and summary records from saved updater failure reports. |
| `web` | nginx access and error logs. For Fluidd and Mainsail browser errors, collect the console output from the PC where the browser runs. |

Collect RAM-backed logs before rebooting. The printer reuses that storage on
the next boot, and rotation can remove older messages during the current boot.
Klipper and Moonraker logs and saved boot and update reports survive on
persistent storage. Print Watch images are available only for sessions that
saved captures.

Print Watch trial captures use the latest saved detection per mode, or the
latest session when no detection was saved. Exact bed-debris alert capture and
failed-print threshold capture use their latest session with saved inputs.
A newer threshold capture is included even if its crossing did not lead to a
confirmed detection. These modes appear in separate ZIP directories under
`print-watch/`: `failed-print`, `bed-debris`, `bed-debris-alert` and
`failed-print-threshold`.

The collector reads the capture directories from the live Print Watch CFG or
legacy JSON configuration. It also checks the default printer filesystem path
`/mnt/UDISK/.k2-unlocked/scratch/print-watch/failed-print-threshold`,
including when the saved configuration omits the new setting or capture has
since been disabled. If a custom threshold directory and the default both have
saved inputs, the newest session is used. Missing directories are skipped;
symlinks and unrelated files are excluded. Inputs stream directly into the ZIP
without staging copies in RAM or on printer storage. The USB Gather Logs action
runs this same collector with all groups selected.

The ZIP contains the original log content. Keep it private and review any
excerpt or image before attaching it to a report. Use the project's
[documentation privacy policy](documentation-privacy.md) to check what you
can share.

## Change the collector

Edit [`packaging/runtime/k2-logs`](../../packaging/runtime/k2-logs) in the
distribution repository. The firmware assembler copies it into the root
filesystem, so collector changes ship with the firmware image. Run the
collector and assembly tests from the distribution repository root.

```sh
python3 -B -m unittest discover -s packaging/tests -p 'test_log_collector.py'
python3 -B -m unittest discover -s packaging/tests -p 'test_assembled_trial.py'
```
