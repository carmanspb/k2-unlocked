# 1. Run compatibility check

!!! abstract "At a glance"
    - **Why was it created?** I did not want to brick my printer.
    - **What does it do?** Temporarily boots the K2 Unlocked kernel in the inactive firmware slot, checks basic hardware and restores the slot afterward.
    - **Who is it for?** K2 Plus and K2 Pro owners. Base K2 owners can submit a read-only hardware report. A pass verifies kernel compatibility, not printing.
    - **What if it fails?** Follow the [recovery steps](#recovery) and [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) to help improve support.

    TL;DR? [Jump to instructions](#before-you-begin)

## Minimum stock firmware for the development check

| Printer | Minimum Creality firmware | Available action |
| --- | --- | --- |
| K2 Plus | 1.1.5.5 | Kernel trial and installation |
| K2 Pro | 1.1.8.3 | Kernel trial and installation |
| Base K2 | 1.1.7.1 | Read-only hardware report only |

If your version is older, update through Creality before running setup. If the version cannot be read, setup stops.

On base K2, use `--preflight` after downloading the compatibility tool. It prints a report without staging a kernel or rebooting. [Submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) with **Inventory only** and **Read-only hardware report**. Stop there. The trial and installation instructions apply only to Plus and Pro.

## Why should I run it?

Two printers of the same model can have different screens or other parts. The check tries the K2 Unlocked kernel on your own printer before you install.

Start with your [printer model](../home/Printer-compatibility.md). The check identifies the hardware automatically. You do not need to open the printer or look up part numbers.

## How does the check protect stock Creality firmware?

Creality K2 printers have two firmware slots, A and B.<br/>
The tool checks which slot is currently running and confirms that it is also the
default boot slot.

If you start from A, the check uses B. If you start from B, it uses A. The slot you started from keeps its firmware and stays the default.
The process stops before staging if K2 Unlocked does not support your boot setup.

The tool backs up the inactive slot's kernel and root filesystem before
writing the test files. Then nicely asks the bootloader to use that slot once.
>[!NOTE]
>The temporary request uses the existing bootloader settings and does not modify it. The bootloader itself, partition layout,overlay, factory identity storage,and default slot selection stay intact.

After the printer returns to stock Creality, the **--report** command restores the inactive slot and verifies the restoration before deleting
the backups.

## What does it check?

| Check | What does it show |
| --- | --- |
| Before the test | The check confirms that your model and boot setup are supported and both firmware slots are available. |
| Startup | The printer starts the test kernel and loads the settings for your model. |
| Touchscreen | Tap each of the five targets as it appears. After five minutes the test continues even if you missed a target. |
| Storage | The test checks whether it can read the printer’s shared storage. |
| Recovery | The check verifies that your original system is still the default and the other slot was restored. |

The development build also tests the chamber camera without saving images and collects available controller versions. These extra checks can show **Unverified** even when the overall result is **Passed**.

If the check stops before the test starts, please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml). Choose **Blocked** and paste the hardware report if one appeared. Otherwise, describe where the check stopped and include the error with private details removed.

## What if the printer hangs?

Follow the [recovery steps](#recovery) if stock Creality does not return within the wait shown before the test.

>[!NOTE]
>**There is still a risk.** The check writes to printer storage and boots a different kernel. A failure can cause data loss, prevent the printer from booting, or damage hardware. Keep the test directory and backups until the report verifies restoration.
>I had plenty of kernels fail to start while I was developing it. And I have a backup of my bootloader and haven’t had to use it.

## Before you begin

> [!WARNING]
> **No warranty or obligation to repair**
> The tool, test images and instructions are provided "as is", without warranty,to the extent permitted by applicable law. You accept the risks of running the test, including damage to the printer, loss of data and recovery costs.
>
> To the extent permitted by applicable law, the project's authors, contributors and distributors are not liable for losses or damage arising from use of the test and have no obligation to provide support, recovery, repairs, replacement hardware or compensation, unless separately agreed in writing or required by law. Reporting a problem does not create such an obligation.

- Confirm root SSH access to stock Creality and Internet access from the printer to GitHub.
- Make sure you have at least 500 MB on /mnt/UDISK for the compatibility test files and logs
  ```sh
  df -h /mnt/UDISK
  ```
- Finish any print, set heater targets to zero, retract filament and let the printer cool.
- Be ready to be near the printer when script switch printer to kernel test. It will notify you.


## Step 1. Set up the check

Paste this block into a root SSH session on stock Creality. It downloads the launcher and verifies and
unpacks the Compatibility Check from the latest stable Platform release,
including the test images.

```sh
umask 077 &&
  mkdir -p /mnt/UDISK/k2-unlocked/kernel-test &&
  cd /mnt/UDISK/k2-unlocked/kernel-test &&
  python3 -c "from urllib.request import urlretrieve; urlretrieve('https://raw.githubusercontent.com/carmanspb/k2-unlocked-platform/main/compatibility-check/installer/install.py', 'kernel-test.py')" &&
  python3 kernel-test.py
```

> [!TIP]
> To select an exact published version, add `--release RELEASE_TAG` to the last line. Use the full tag, including any alpha or beta suffix.

Wait for `Installed kernel-test` message. If setup fails or says the bundle supplies
setup tools only, stop here.

### Base K2 only

Run this command and stop after copying the report. Do not proceed to Step 2.

```sh
cd /mnt/UDISK/k2-unlocked/kernel-test && python3 kernel-test.py --preflight
```

## Step 2. Start the check on K2 Plus or K2 Pro

```sh
cd /mnt/UDISK/k2-unlocked/kernel-test && python3 kernel-test.py --start
```
The script stages the test(it make take a while) and restarts the printer, closing SSH.

> [!TIP]
> If stock Creality has not returned and SSH is still unavailable 10 minutes after restart, follow [Recovery](#recovery).

## Step 3. Get the result

Once stock Creality firmware is running again, reconnect over SSH and run:

```sh
cd /mnt/UDISK/k2-unlocked/kernel-test && python3 kernel-test.py --report
```

The tool tells you whether the tested kernel is compatible with your printer, incompatible, or whether compatibility could not be confirmed. You'll see the kernel version and a breakdown of each individual check.

It also restores the test slot and saves a [results ZIP](#what-is-in-the-results-zip) in `results/`.

> [!IMPORTANT]
> If restoration or cleanup is interrupted, run `--report` again. If restoration fails, follow [Recovery](#recovery). Do not delete or move the test folder until restoration is confirmed.

**What happens next?**

- **Passed:** Continue to [Install K2 Unlocked](02-install.md).
- **Failed or inconclusive:** Stop before installation. Include the failed step and any redacted error in your report.

Once restoration is confirmed, please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml), even if everything worked.

1. Select your printer model, the result shown and **Compatibility check**.
2. Copy from **Hardware report** through **End hardware report** in the terminal or `summary.txt`. Leave any `unknown` entries as they are.
3. Review the text and paste it into **Hardware report**. Tell us what you saw, such as a blank screen or a missed tap.

GitHub issues are public. Remove identifying details and keep the full ZIP and backups private.

You can run `--report` again to view the saved result.

## Optional. Remove the test folder

When the check passed and `--report` confirmed restoration and finished cleanup, you can delete the remaining test folder. Copy the results ZIP to your computer first if you want to keep it.

```sh
cd / && rm -rf -- /mnt/UDISK/k2-unlocked/kernel-test
```
This deletes the compatibility-check launcher and all saved results in that folder. No compatibility-check files remain there after the command succeeds.

## What is in the results ZIP?

| File | Contents |
| -- | --- |
| `summary.txt` | The tested kernel version, verdict, and checklist shown by the report command. |
| `result.json` | The kernel version, verdict, reason, and individual check results. |
| `startup.log`, `early-startup.log`, `device-tree-checkpoint.log` | Startup evidence recovered from the trial. A log is included when it was available. |
| `boot-state-before-restore.json` | The default and trial slots and the status of the one-time boot request before recovery. |
| `staging-diagnostics.json`, `recovery-timing.json` | Available staging checks and recovery timing. |

## Recovery

1. Allow up to 10 minutes from the restart and SSH disconnection for stock Creality to return.
2. If it is still unavailable, turn the printer off, wait 10 to 15 seconds,  and turn it on. The original firmware should start if the one-time request  was consumed and the normal boot route is healthy.
3. After the original firmware is running, reconnect over SSH and run the manual recovery:

   ```sh
   cd /mnt/UDISK/k2-unlocked/kernel-test
   python3 kernel-test.py --report --manual-recovery
   ```
4. Confirm that the report verifies restoration. If reporting stops, run the
   same report command again from the same directory. Keep its backups until
   restoration is verified.

>[!TIP]
>If stock Creality still will not boot, see [USB firmware recovery](#if-the-original-firmware-still-will-not-start).

## If the original firmware still will not start

If stock firmware still cannot boot after a power cycle, stock SSH and
the report command are unavailable. Recovery may require reflashing stock
firmware from a computer over the board's USB service connection. Flashing
can erase printer data.

- **K2 Plus:** Use the model-specific recovery image and instructions from the
  [official Creality K2 Plus firmware flashing procedure](https://wiki.creality.com/en/k2-flagship-series/k2-plus/firmware-flashing).
- **K2 Pro:** Ask Creality Support for the recovery procedure and image for your model. The linked flashing procedure is for the K2 Plus.
