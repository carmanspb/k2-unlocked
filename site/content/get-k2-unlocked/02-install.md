# 2. Try K2 Unlocked

!!! abstract "At a glance"
    - **What's next?** Install K2 Unlocked in the other firmware slot and **boot it once**. Stock Creality stays your default while you try it.
    - **Who is it for?** K2 Plus on stock **1.1.5.5** or later and K2 Pro on stock **1.1.8.3** or later, after passing the [kernel compatibility check](01-kernel-compatibility.md).
    - **Only need a hardware report?** You can [share a report without installing](../faq/09-hardware-report.md) on any stock firmware version, including base K2.
    - **What to do after installation?** [Set up and calibrate](../guides/01-setup.md), [set up your slicer](../guides/02-slicer-setup.md), [start a print](../features/03-touchscreen/04-touchscreen-start-a-print.md).
    - **I love it. What's next?** Keep K2 Unlocked by [making it the default](03-make-default.md)

## Why boot once?
It just a safety precaution.
Kernel failure, is not only one thing that can go wrong during boot of Linux system.
Installer boots K2 Unlocked the same way as [kernel compatibility check](01-kernel-compatibility.md).

## What happens to stock Creality?

The installer checks your printer, verifies the downloaded package, and writes K2 Unlocked to the slot you are **not** booted from. It verifies it before requesting a one-time boot.
The running stock firmware stays in place and remains the default. The old contents of the other slot are overwritten, not backed up.
Stock Creality stays your default while you try **K2 Unlocked**. Simple reboot or powercycle will return you to stock.

>[!NOTE]
> If you already run K2 Unlocked and want a newer version, see [Update K2 Unlocked](../guides/05-updates.md) instead.

## Before you begin


- Finish the [kernel compatibility check](01-kernel-compatibility.md) and confirm it passed and restored the test slot. Do not continue if it failed or was inconclusive.
- Start from your default stock Creality firmware. Finish any print,unload filament,clean the bed, turn the heaters off, and let the printer cool.
- SSH to the printer. The printer needs Internet access to reach GitHub.


The installer checks your printer model and firmware version automatically. See [printer compatibility](../compatibility/Printer-compatibility.md#minimum-stock-creality-firmware) for the full support table.

| Printer | Minimum stock version |
| --- | --- |
| K2 Plus | 1.1.5.5 |
| K2 Pro | 1.1.8.3 |
| Base K2 | 🔴 No support yet for installation |

If the installer stops, follow the message it shows. Please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) and choose **Installation**. If a prerequisite stopped you, select **Blocked**. Paste the reviewed hardware report or, if none appeared, the error with private details removed. Nothing is uploaded automatically.

> [!WARNING]
> Install at your own risk. Installation can cause printer damage or data loss, and recovery is not guaranteed. The firmware is provided “as is,” without warranty to the extent permitted by applicable law. Do not disconnect power while the installer is writing firmware.

## Step 1. Download the firmware

If you previously tried K2 Unlocked and returned to stock, [remove the previous installation files](#remove-installation-files) before downloading a newer release. Keep the old package and launcher until cleanup is complete.

Run this in the printer’s SSH session:

```sh
umask 077 &&
  python3 -c "from tempfile import NamedTemporaryFile; from urllib.request import urlretrieve; from runpy import run_path; f = NamedTemporaryFile(suffix='.py'); urlretrieve('https://raw.githubusercontent.com/carmanspb/k2-unlocked/main/installer/setup.py', f.name); run_path(f.name, run_name='__main__')"
```

## Step 2. Start the one-time trial

```sh
cd /mnt/UDISK/k2-unlocked/installation/package && python3 k2-install.py --boot-once
```

The process will take a while as the installer verifies the files and integrity of installation.
After everything looks good it restarts the printer.

## Step 3. Try K2 Unlocked

Finish the first-time setup on the touchscreen. Check that you can reach the web interface and that the camera and features you use respond. Then try a small print.

If something doesn't work as expected, please [send a compatibility report](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) and tell us what you saw. Your report helps us update the [hardware support tables](../compatibility/Printer-compatibility.md#hardware-variants).

- **Keep it:** [Make K2 Unlocked the default](03-make-default.md).
- **Go back:** Restart the printer. Once the one-time boot request has been used, it starts stock Creality again. This does not erase the K2 Unlocked slot.
- **It didn’t start:** Follow the [recovery steps](#what-if-k2-unlocked-does-not-start).

## What if K2 Unlocked does not start?

Do not cut power while the installer is writing. After it has restarted the printer, give it several minutes to start. If K2 Unlocked never comes up, turn the printer off, wait 10–15 seconds, and turn it back on. You will boot in stock Creality.

## Step 4. Prepare a test print {#step-4-use-it}

Finish the [setup wizard and calibration](../guides/01-setup.md).

> [!IMPORTANT]
> **Before your first print**, [configure your slicer](../guides/02-slicer-setup.md) and reslice your model. Stock Creality G-code can fail on K2 Unlocked, even during a one-time trial.

Send the new file from your slicer or [start it from the touchscreen](../features/03-touchscreen/04-touchscreen-start-a-print.md).

## Remove installation files

This is optional. After booting in K2 Unlocked and confirming it starts normally, connect over SSH as root and run:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-cleanup.py
```

The script removes the downloads from `/mnt/UDISK/k2-unlocked/installation/`, not the installed firmware, your settings or printer data, or the firmware switcher. It stops if recovery or an update is pending. If cleanup is interrupted, run the same command again.

If you decided not to keep the trial and are back in your original default firmware, use the cleanup tool from the package you installed:

```sh
python3 /mnt/UDISK/k2-unlocked/installation/package/k2-cleanup.py --discard-trial
```

This does not require K2 Unlocked to have started. If the package's cleanup tool has already been removed during an earlier cleanup, use the shared copy if available:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-cleanup.py --discard-trial
```

That removes the trial downloads. It does not erase the K2 Unlocked slot or restore the old contents of that slot. If cleanup stops, keep the existing files and share the error in a [compatibility report](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

If you only downloaded the firmware and never started the installer, use the existing package or move the entire installation folder aside before downloading a newer release. Do not move it if an installation or recovery was started.
