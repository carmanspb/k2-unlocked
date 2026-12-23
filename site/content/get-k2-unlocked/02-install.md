# Install K2 Unlocked

!!! abstract "At a glance"
    - **What happens?** Install K2 Unlocked in the other firmware slot and start it once. Stock Creality stays your default while you try it.
    - **Who is it for?** K2 Plus and K2 Pro owners whose printer passed the [kernel compatibility check](01-kernel-compatibility.md). Check the release notes for your model and starting stock firmware.
    - **What happens next?** Try a small print. Keep K2 Unlocked by [making it the default](03-make-default.md), or restart to return to stock.

    [Jump to instructions](#before-you-begin)

## What happens to stock Creality?

The installer checks your printer, verifies the downloaded package, and writes K2 Unlocked to the slot you are **not** booted from. It reads back what it wrote before requesting a one-time boot. The running stock firmware stays in place and remains the default. The old contents of the other slot are overwritten, not backed up.

If you already run K2 Unlocked and want a newer version, see [Update K2 Unlocked](../guides/08-updates.md) instead.

## Before you begin

> [!WARNING]
> Install at your own risk. Installation can cause printer damage or data loss, and recovery is not guaranteed. The firmware is provided “as is,” without warranty to the extent permitted by applicable law. Do not disconnect power while the installer is writing firmware.

- Finish the [kernel compatibility check](01-kernel-compatibility.md) and confirm it passed and restored the test slot. Do not continue if it failed or was inconclusive.
- Start from your default stock Creality firmware. Finish any print, turn the heaters off, and let the printer cool.
- Connect to the printer [over SSH as root](01-kernel-compatibility.md#before-you-begin). The printer needs Internet access to reach GitHub.

## Step 1. Download the firmware

Run this in the printer’s SSH session:

```sh
umask 077 && mkdir -p /mnt/UDISK/k2-unlocked/installation && cd /mnt/UDISK/k2-unlocked/installation &&
  python3 -c "from urllib.request import urlretrieve; urlretrieve('https://raw.githubusercontent.com/carmanspb/k2-unlocked/main/installer/setup.py', 'setup.py')" &&
  python3 setup.py
```

Wait for **Firmware downloaded and verified. No firmware has been installed.** Setup uses the latest public stable release. If there isn’t one, it stops rather than selecting a draft or prerelease.

If the `installation/package` folder already exists, setup leaves it alone. Check whether it belongs to an installation that still needs to finish before removing anything.

## Step 2. Start the one-time trial

```sh
cd /mnt/UDISK/k2-unlocked/installation/package && python3 k2-install.py --boot-once
```

Read the warning and enter the acknowledgment exactly as shown. Keep the printer powered on. The installer verifies the write, then restarts the printer into K2 Unlocked and closes SSH. Stock Creality remains the default.

## Step 3. Try K2 Unlocked

Finish the first-time setup on the touchscreen. Check that you can reach the web interface and that the camera and features you use respond. Then try a small print.

- **Keep it:** [Make K2 Unlocked the default](03-make-default.md).
- **Go back:** Restart the printer. Once the one-time boot request has been used, it starts stock Creality again. This does not erase the K2 Unlocked slot.
- **It didn’t start:** Follow the [recovery steps](#what-if-k2-unlocked-does-not-start).

## What if K2 Unlocked does not start?

Do not cut power while the installer is writing. After it has restarted the printer, give it several minutes to start. If K2 Unlocked never comes up, turn the printer off, wait 10–15 seconds, and turn it back on. Stock Creality should start if the one-time request was consumed and the normal boot path is healthy.

If stock still won’t start, see [USB firmware recovery](01-kernel-compatibility.md#if-the-original-firmware-still-will-not-start) for your model. USB recovery can erase printer data. Keep the installation files if startup did not succeed.

## Remove installation files

This is optional. After making K2 Unlocked the default and confirming it starts normally again, connect over SSH as root and run:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-cleanup.py
```

The script removes the downloads from `/mnt/UDISK/k2-unlocked/installation/`, not the installed firmware, your settings or printer data, or the firmware switcher. It stops if recovery or an update is pending. If cleanup is interrupted, run the same command again.

If you decided not to keep the trial and are back in your original default firmware, use this instead:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-cleanup.py --discard-trial
```

That removes the trial downloads. It does not erase the K2 Unlocked slot or restore the old contents of that slot.
