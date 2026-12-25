# 1. Run compatibility check

!!! abstract "At a glance"
    - **Why was it created?** I did not want to brick my printer.
    - **What does it do?** Temporarily boots the K2 Unlocked kernel in the inactive firmware slot, checks basic hardware and restores the slot afterward.
    - **Who is it for?** K2 Plus and K2 Pro owners. K2 support is still in development. A pass verifies kernel compatibility, not printing.
    - **What if it fails?** Follow the [recovery steps](#recovery) and [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) to help improve support.

    TL;DR? [Jump to instructions](#before-you-begin)

## Why should I run it?
[K2 Unlocked kernel](../features/00-platform/02-platform-kernel.md) was fully tested on **my** "daily driver" Creality K2 Plus with CFS</br>
There is no guarantee that Creality did not silently introduce new mainboard revision, that use different hardware components.
Hardware revisions, including mainboards with different components, may behave differently.
Another limitation is in the kernel, that Creality FW uses. It does not allow proper test of another kernel in memory as,for example, Ubuntu does.

> [!TIP]
> Check [printer compatibility](../home/Printer-compatibility.md) first. For individual parts, see [K2 Plus hardware support](../home/K2-Plus-hardware.md) or [K2 Pro hardware support](../home/K2-Pro-hardware.md).

## How exactly does the check protects stock Creality fw?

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
| Model and stock boot setup | Whether used kernel supports your printer and its current boot setup. |
| A and B firmware slots | Both slots must have their expected kernel and root filesystem partitions before the test can start. |
| Default boot slot | Whether the running slot matches the default before staging and whether that default is still the same after the test. |
| Kernel and test filesystem | Whether the expected kernel starts and mounts the test filesystem read-only. |
| Device tree | Whether the kernel selected the hardware description for your printer model. |
| Startup evidence | Which CPU cores are online, how much RAM the kernel sees, and what the bounded startup log recorded. |
| Touchscreen | Whether the test kernel detects a direct multitouch input device. |
| Touchscreen input | Check includes touchscreen test, that ask you to touch 5 different targer touchscreen targets as they appear. If you skip them, the test continues after five minutes and leaves the touchscreen unverified.|
| Printer storage (UDISK) | Whether the test kernel can access the printer’s shared storage. |

### Additional diagnostics in the development build

Preflight verifies the package, stock boot mode, printer model, LCD selector, firmware slots and test files. The screen and touch tests run during the trial boot. If preflight stops after verifying the package, you can share the stock hardware block and a redacted error. A package verification failure may prevent the block from appearing.

Help us track which hardware works and which needs support. Please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) even if everything worked. Review the text from **Hardware report** through **End hardware report** and paste it into the **Hardware report** field. GitHub issues are public. Keep logs, ZIP files and backups private. If the check stopped, include the redacted error separately. An unknown value means the check could not identify that component.

| Check | What it tells you |
| --- | --- |
| Chamber camera | The trial requests 30 H.264 frames at 15 FPS on the dedicated chamber port. It uses 1080p on the Plus and 720p on the Pro. It records timing and errors without saving images. Unknown camera IDs are recorded for review. |
| Controller versions | After restoration, the report asks stock Klipper for the main and nozzle MCU versions and reads available stock startup records. |

These observations do not determine the kernel verdict. A missing camera or unavailable controller version can leave a diagnostic unverified.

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

## Step 2. Start the check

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

Once restoration is confirmed, please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) for any result. Paste the reviewed hardware block from the end of the checklist or `summary.txt` into **Hardware report**. Keep the full ZIP and backups private.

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
