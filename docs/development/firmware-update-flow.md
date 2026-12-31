# Full firmware upgrades from the touchscreen

Use this guide to trace a K2 Plus or K2 Pro upgrade and find out which
operating system should boot if it stops. **Keep the printer powered on
throughout the upgrade.** The touchscreen and SSH can disconnect while the
printer switches kernels.

This flow covers full firmware releases built with the
[RAM updater from the selected Platform revision](../../.github/actions/assemble-firmware/action.yml).
Physical boot and
recovery still need verification on each hardware variant. For package
updates, see [Software updates](../distribution%20and%20updates/updates.md).

## From the touchscreen to the first confirmed boot

Open **Settings → System → Software updates** or open the release notes from the
Home screen notification. Review the release notes and open individual component
notes as needed. Tap **Upgrade firmware** to close the notes and open the separate
confirmation. If the screen says **Check filament**, tap **Go to Filament** and
unload before retrying. Tap **Upgrade** to confirm. The upgrade replaces extra software
and local system changes. Older firmware versions use the label **Update**.

```mermaid
flowchart TD
    A["Touchscreen · Software updates"] --> B{"Eligible signed release?"}
    B -->|No| C["Check the channel or stay on this version"]
    B -->|Yes| D["Review release notes and confirm Upgrade"]
    D --> E{"Printer idle, filament clear and offer current?"}
    E -->|No| F["Resolve the prompt and check again"]
    E -->|Yes| G["K2 System downloads or reuses verified firmware and updater"]
    G --> H["Downloaded updater records hardware and selects candidate device tree"]
    H --> I{"Handoff checks pass?"}
    I -->|No| J["Stop before replacing the installed system"]
    I -->|Yes| K["Stop services and start candidate kernel in RAM"]
    K --> L{"Kernel starts and required checks pass?"}
    L -->|No| M["No firmware writes · retain previous boot default"]
    L -->|Yes| N["Verify payloads, back up settings and prepare calibration"]
    N --> O{"Backup and calibration checks pass?"}
    O -->|No| M
    O -->|Yes| P["Record original default and select Creality"]
    P --> Q{"Creality default verified?"}
    Q -->|No| R["Stop before writes · inspect boot selection"]
    Q -->|Yes| S["First destructive write · replace K2 root filesystem"]
    S --> T{"Root filesystem readback passes?"}
    T -->|No| U["Preserve logs and check Creality recovery"]
    T -->|Yes| V["Write K2 boot image and verify readback"]
    V --> W{"Readback, fallback and settings reset succeed?"}
    W -->|No| U
    W -->|Yes| X{"One-time boot into updated K2 Unlocked succeeds?"}
    X -->|No| U
    X -->|Yes| Y{"Trial identity and startup health checks pass?"}
    Y -->|No| U
    Y -->|Yes| Z["Restore original boot preference and clean up staged files"]
    Z --> AA["K2 System reports completion"]
    classDef stop fill:#fff1d6,stroke:#a44d00,color:#542a00
    classDef write fill:#ffe4e6,stroke:#be123c,color:#881337
    classDef done fill:#dcfce7,stroke:#15803d,color:#14532d
    class J,M,R,U stop
    class S write
    class AA done
```

The installed K2 System verifies signed release metadata and the hashes
of the firmware ZIP and `updater.cpio.gz`. The downloaded updater records
the running hardware and checks the candidate device tree against the model
and LCD selector. It preserves reserved memory ranges when it loads the
kernel with `kexec`. The candidate runs from RAM before the updater writes
either firmware partition. Only the subsequent trial boot exercises the
normal bootloader path.

## Hardware checks in RAM

| Check | What the updater verifies | If it fails |
| --- | --- | --- |
| Kernel and board | Expected kernel release, supported printer model and selected device tree | Stop |
| Display | Framebuffer and the expected panel initialization message | Stop |
| Touchscreen | Direct multitouch input registration, without asking you to tap targets | Stop |
| Network | Each previously driver-bound `wlan0` or `eth0` interface has a driver again. This does not test connectivity. | Stop |
| Storage and recovery | UDISK identity, partition layout, K2 and Creality slot identities, boot state and space for extraction | Stop |
| Chamber camera | Capture 30 frames without errors at the model's expected resolution | Warn and continue |
| Nozzle camera | If USB ID `32e6:9221` appeared before restart, check that it appears again. Capture remains untested. | Warn and continue |

During RAM maintenance, the screen shows **Firmware upgrade in progress**
with the current stage: **Checking compatibility**, **Preparing firmware**,
**Writing firmware**, **Verifying firmware**, or **Restarting printer**.
The write and readback stages show progress for the current image. A failure
shows **Firmware upgrade failed** with the reason and reporting instructions.

A kernel hang can prevent the updater from writing a failure message.
The last saved checkpoint can then be the only evidence. A blank screen
alone does not tell you whether a write has started. If the RAM maintenance
screen reports a failure, follow its power-cycle instruction. The screen
does not promise which firmware will boot.

## What happens to the slots

In this example, A holds K2 Unlocked and B holds Creality. Reverse the
letters if the printer runs K2 Unlocked from B. The **running slot** and
the **default for the next normal boot** can differ.

| Stage | Slot A | Slot B | Default |
| --- | --- | --- | --- |
| Download, RAM checks and configuration backup | Existing K2 Unlocked intact | Creality intact | Original choice |
| After fallback selection succeeds | Existing K2 Unlocked intact | Creality intact | B |
| First root filesystem write through boot image verification | Previous installation may be lost | Creality intact | B |
| One-time trial boot into A | Updated K2 Unlocked under test | Creality intact | B |
| Successful confirmation | Updated K2 Unlocked | Creality intact | Original choice |

The configuration archive preserves settings. Restoring the old system
requires reinstalling that firmware. After both readbacks pass, the updater merges supported hardware settings and
calibration, resets other archived settings to the new defaults, and keeps
backups. Basic preferences and completed setup are retained. See [what the RAM updater changes](firmware-upgrades.md#what-the-ram-updater-changes).

## First-boot confirmation

K2 System checks the signed stage, boot origin, running slot, assembly and
kernel. It allows up to three minutes for the one-time boot request to clear,
Klipper and the motor controller to report ready, and Klipper, Moonraker,
the touchscreen backend and the touchscreen service to be running.

If those checks fail, Creality remains the default for the next normal boot.
A timeout does not force a reboot. If they pass, K2 System restores the
automatic package setting and the previous boot preference. A printer that
started K2 Unlocked just once from Creality can therefore confirm the upgrade
and still default to Creality. Cleanup can fail after the default is restored.
[Verify the version, default and update status](firmware-upgrades.md#what-counts-as-success).

## Diagnostics and reporting

The touchscreen reports download failure separately from upgrade failure. Check
your connection and retry after a download failure. If the upgrade fails or
is reported as incomplete after restart, follow the reporting instruction. Save the evidence before retrying. A later attempt can replace these files
in the printer's `/mnt/UDISK/` directory.

| File | What it tells you |
| --- | --- |
| `K2-upgrade.log` | Progress through handoff, writing and the trial boot request |
| `K2-update-report.txt` | Hardware assessment, check outcomes and last saved status |
| `K2-update-report.json` | Structured data for comparing the original and candidate systems |
| `K2-update-report.zip` | The text and JSON reports together. Save the upgrade log separately. |

The RAM report ends before first-boot confirmation. Check `firmware.status`
for the final result. A verified upgrade records completion; a failed attempt
that returns to the previous K2 Unlocked installation is reported as failed
by versions with persistent upgrade status support. A failure before report creation can leave older files
in place. Compare the recorded kernel and stage with the attempt you are
investigating.

Use the [log collector's update group](collect-printer-logs.md) and inspect
the exported archive. Older collectors can omit the report files. Keep
private logs and archives out of public issues. Review the text report and
share only the relevant hardware and failure details.
