# 2. Try K2 Unlocked

!!! abstract "At a glance"
    - **What's next?** Install K2 Unlocked in the other firmware slot and **boot it once**. Stock Creality stays your default while you try it.
    - **Who is it for?** K2 Plus and K2 Pro owners whose printer passed the [kernel compatibility check](01-kernel-compatibility.md).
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

The development installer checks the running Creality firmware before installation.

| Printer | Minimum stock version |
| --- | --- |
| [K2 Plus](../home/K2-Plus-hardware.md) | 1.1.5.5 |
| [K2 Pro](../home/K2-Pro-hardware.md) | 1.1.8.0 |

A passing kernel check alone does not establish installer eligibility. If the installer stops, read the message and check the version and printer model. If a hardware report appears, please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml). Paste the reviewed block into **Hardware report** and include the redacted error separately. Keep the full log private. Nothing is uploaded automatically.

> [!WARNING]
> Install at your own risk. Installation can cause printer damage or data loss, and recovery is not guaranteed. The firmware is provided “as is,” without warranty to the extent permitted by applicable law. Do not disconnect power while the installer is writing firmware.

- Finish the [kernel compatibility check](01-kernel-compatibility.md) and confirm it passed and restored the test slot. Do not continue if it failed or was inconclusive.
- Start from your default stock Creality firmware. Finish any print,unload filament,clean the bed, turn the heaters off, and let the printer cool.
- SSH to the printer. The printer needs Internet access to reach GitHub.

## Step 1. Download the firmware

Run this in the printer’s SSH session:

```sh
umask 077 && mkdir -p /mnt/UDISK/k2-unlocked/installation && cd /mnt/UDISK/k2-unlocked/installation &&
  python3 -c "from urllib.request import urlretrieve; urlretrieve('https://raw.githubusercontent.com/carmanspb/k2-unlocked/main/installer/setup.py', 'setup.py')" &&
  python3 setup.py
```

### Optional hardware report

With the development installer downloaded, run this command from the installation package directory.

```sh
cd /mnt/UDISK/k2-unlocked/installation/package && python3 k2-install.py --hardware-report
```

This prints the detected hardware without requesting a boot or installation. On stock firmware, it shows the stock system identifiers. During a full K2 Unlocked trial, it also checks the running Wi-Fi driver and whether the printer is associated with a network. Association alone does not verify internet access.

Help us track which hardware works and which needs support. Please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) even if everything worked. Review the text from **Hardware report** through **End hardware report** and paste it into the **Hardware report** field. GitHub issues are public. Keep logs, ZIP files and backups private.

## Step 2. Start the one-time trial

```sh
cd /mnt/UDISK/k2-unlocked/installation/package && python3 k2-install.py --boot-once
```

The process will take a while as the installer verifies the files and integrity of installation.
After everything looks good it restarts the printer.

## Step 3. Try K2 Unlocked

Finish the first-time setup on the touchscreen. Check that you can reach the web interface and that the camera and features you use respond. Then try a small print.

- **Keep it:** [Make K2 Unlocked the default](03-make-default.md).
- **Go back:** Restart the printer. Once the one-time boot request has been used, it starts stock Creality again. This does not erase the K2 Unlocked slot.
- **It didn’t start:** Follow the [recovery steps](#what-if-k2-unlocked-does-not-start).

## What if K2 Unlocked does not start?

Do not cut power while the installer is writing. After it has restarted the printer, give it several minutes to start. If K2 Unlocked never comes up, turn the printer off, wait 10–15 seconds, and turn it back on. You will boot in stock Creality.

## Step 4. Use it!!
 - Finish first time [setup wizard](../guides/01-setup.md),
 - [Set up your slicer](../guides/02-slicer-setup.md) and slice a test print.
 - Run a print as you usually do or [start it from touchscreen](../features/03-touchscreen/04-touchscreen-start-a-print.md)


## Remove installation files

This is optional. After booting in K2 Unlocked and confirming it starts normally, connect over SSH as root and run:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-cleanup.py
```

The script removes the downloads from `/mnt/UDISK/k2-unlocked/installation/`, not the installed firmware, your settings or printer data, or the firmware switcher. It stops if recovery or an update is pending. If cleanup is interrupted, run the same command again.

If you decided not to keep the trial and are back in your original default firmware, use this instead:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-cleanup.py --discard-trial
```

That removes the trial downloads. It does not erase the K2 Unlocked slot or restore the old contents of that slot.
