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
collect Klipper and Moonraker together, Hardware Bus and Klipper together, or Camera and boot logs together.

```sh
ssh -T root@PRINTER_HOST k2-logs klipper moonraker > printing.zip
ssh -T root@PRINTER_HOST k2-logs hardware-bus klipper > hardware-bus.zip
ssh -T root@PRINTER_HOST k2-logs camera boot > camera-boot.zip
ssh -T root@PRINTER_HOST k2-logs --help
```

Open `summary.txt` in the ZIP to confirm the requested groups, collection
time, and sources that failed to read or were truncated during collection.
Use `unzip -t camera-boot.zip` to check the archive after a transfer. If SSH disconnects before the command finishes,
run it again to replace the partial ZIP.

## Choose log groups

| Group | Sources |
| --- | --- |
| `boot` | Kernel messages, OpenRC startup output and service status, and saved boot reports when present. |
| `camera` | Camera service messages from syslog. |
| `creality-bridge` | Creality Bridge service messages and retained standalone logs from older builds. |
| `hardware-bus` | K2 Hardware Bus persistent summary log and retained midnight-dated rotations in its own directory, when present. |
| `klipper` | Klipper's current log and retained rotations, including configuration text written by Klipper. |
| `moonraker` | Moonraker's current log and retained rotations, including configuration text written by Moonraker. |
| `network` | Tagged network, DHCP, and Wi-Fi messages. |
| `print-watch` | Print Watch service messages and saved NV12 inputs, frame traces and summaries for exact bed-debris alerts and failed-print threshold crossings. |
| `ssh` | Dropbear messages and SSH startup logs when present. |
| `system` | Shared syslog and rotations, login records, and tagged logs from K2 System and supported OS services. |
| `timelapse` | Timelapse service messages. Finished recordings live in the printer's media directory. |
| `touchscreen` | Touchscreen UI and backend messages, plus retained standalone logs from older builds. |
| `update` | `K2-upgrade.log`, the available K2-update-report files (TXT, JSON and ZIP), and summaries of saved update failures. |
| `web` | nginx access and error logs. For Fluidd and Mainsail browser errors, collect the console output from the PC where the browser runs. |

Collect RAM-backed logs before rebooting. The printer reuses that storage on
the next boot, and rotation can remove older messages during the current boot.
Klipper, Hardware Bus, and Moonraker logs and saved boot and update reports
survive on persistent storage. Print Watch images are available only for sessions that
saved captures.

Print Watch alert captures use the latest session with saved NV12 inputs per
mode. A newer failed-print threshold capture is included even if its crossing
did not lead to a confirmed detection. The ZIP uses separate directories:
`print-watch/bed-debris-alert` and `print-watch/failed-print-threshold`.
JPEG trial captures and their retired settings are no longer collected.

The collector reads the capture directories from the live Print Watch configuration. It also checks the default printer filesystem path
`/mnt/UDISK/.k2-unlocked/scratch/print-watch/failed-print-threshold`,
including when the saved configuration omits the new setting or capture has
since been disabled. If a custom threshold directory and the default both have
saved inputs, the newest session is used. Missing directories are skipped;
symlinks and unrelated files are excluded. Inputs stream directly into the ZIP
without staging copies in RAM or on printer storage. The USB Gather Logs action
runs this same collector with all groups selected.

Hardware Bus logs come only from
`/mnt/UDISK/.k2-unlocked/printer_data/logs/hardware-bus/k2-hardware-bus.log`
and its uncompressed midnight-dated rotations. Files with multiple hard
links, raw diagnostic traces, device journals, lock files, and unrelated
files are not collected from this directory. Previous trial logs under
`logs/klipper/k2-hardware-bus.log` and matching dated rotations remain in
place and appear under `hardware-bus/legacy-klipper/` in the ZIP. The
collector never renames, combines, or deletes these log files.

## Export Print Watch training evidence

For training or reviewing model behavior, export only the retained evidence
archives instead of the ordinary printer logs:

```sh
ssh -T root@PRINTER_HOST "k2-logs --print-watch-training" > print-watch-training.zip
```

Use the same command in Windows **Command Prompt** (CMD), not a shell that
converts redirected binary output to text. No Python installation on your
computer is required. Use a new output filename; redirection replaces an
existing file.

This ZIP contains the validated, bounded periodic samples, near-threshold
samples, and confirmed alerts retained by Print Watch. The inner evidence
ZIPs contain the exact 640 × 360 NV12 inputs and their minimal model, score,
event and timing metadata, not the ordinary logs, configuration, credentials,
or printer identifiers. The collector refuses unexpected files, unsafe ZIP
members, and unknown metadata fields. It does not remove the retained samples.
The existing `print-watch` log group still includes service logs, retained
legacy capture sessions and new confirmed alerts; it does not include the
entire periodic training collection.

Training and photo modes cannot be combined with log groups.

## Collect chamber training photos

The camera returns fresh full-resolution JPEGs. The outputs stay on your
computer; the printer does not stage a photo archive or upload anything.

For the automatic **K2 Plus** rising-bed sweep (the same SSH command works
in POSIX shells and Windows CMD):

1. Remove everything from the build plate and ensure the toolhead, camera
   and entire travel path are clear. This command does not detect obstructions.
2. Finish or cancel any print, empty the job queue, and finish all filament
   operations or calibration. Turn off the heaters and let the nozzle, bed
   and chamber cool below 50°C.
3. Home all axes using the normal printer controls, clear any active bed mesh
   and XYZ G-code offset, set movement speed to 100%, and turn on the chamber
   light.
4. Run the command below and do not operate the printer from any other
   interface while the sweep is running.

```sh
ssh -T root@PRINTER_HOST "k2-logs --bed-sweep --confirm-empty-bed" > bed-training.zip
```

The command verifies the printer state, lowers the bed to Z350 before
parking at X175/Y340, and takes 81 photos while raising the bed to Z25. It
uses 6 mm steps from Z350 to Z100, then 2 mm steps to Z25, with shorter
final steps at each boundary. Each move waits for completion and a
settling interval. The ZIP contains the rising sequence of JPEGs and
`manifest.json` with the measured Z positions, capture timestamps and
completion status. The command does not home automatically, change heating,
or return the bed to another position after success or failure.

If the sweep stops, inspect the printer before issuing other commands.
A completed partial archive records a stop reason. If SSH disconnects,
discard the incomplete ZIP and prepare the printer again before retrying.
The printer may finish a move that was already submitted before a connection
failure; no recovery moves are sent.

The automatic sweep is restricted to the geometry of the original K2 Plus
training protocol. For a **K2 Pro**, or to
capture a manually positioned K2 Plus bed, use the normal printer controls
to move to the desired position, wait until idle and capture one photo:

```sh
ssh -T root@PRINTER_HOST "k2-logs --bed-photo" > bed-photo.zip
```

This mode never submits movement. It verifies the camera, model, homed
position, cooldown and idle state, and records an unlabelled JPEG and Z
metadata. Review images and label them before contributing training data.
Images can reveal objects inside your printer; share only what you intend
to share.

Log ZIPs contain the original log content. Keep them private and review any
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
python3 -B -m unittest discover -s packaging/tests -p 'test_training_collector.py'
python3 -B -m unittest discover -s packaging/tests -p 'test_assembled_trial.py'
```
