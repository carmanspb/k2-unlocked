# Install K2 Unlocked

**TL;DR**

Check compatibility, download the latest stable firmware, and start with a
one-time installation. If K2 Unlocked works as expected and you want to keep
using it, make it the default.

K2 Unlocked supports **K2 Plus and K2 Pro**. Check any stock-firmware
requirements in the release notes before installing.

[Jump to instructions](#before-you-begin)

## Why run the compatibility check?

Printers with the same model name can have different hardware revisions.
A compatibility check helps make sure new kernel starts up without problems.

Compatibility check also gathers logs, that can help narrow down root cause of inconclusive or failed
reports and potentially bring support for those cases in the future.

>[!TIP]
>K2 Pro owners:
>Because kernel was not excessively tested on **K2Pro**, this compatibility check helps to minimize
>risks of issues during K2Unlocked installation on that printer model.

Complete the [K2 kernel compatibility check](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/user-guide/kernel-compatibility.md):

- Before your first K2 Unlocked installation.
- When the release includes a different kernel.
- Before moving to a new major Platform release.

>[!TIP]
>Change in major number of release usually means kernel and Platform changes. If you are unsure, run the check.

## How the installer reduces risk

The installer checks your printer and the firmware files before installation.
It writes K2 Unlocked into the other firmware slot, preserving the firmware
you are running. The old contents of that other slot are overwritten and are
not backed up by this installer.

Starting with `--boot-once` lets you try K2 Unlocked while your existing firmware
remains the default. After the one-time request has been consumed, a restart
returns to that default unless you choose to change it.

These checks and the compatibility check reduce risk, but they cannot eliminate it.



## What does the installer check?

| Check | What it means for you |
| --- | --- |
| Printer and firmware support | The package must support your printer and its starting firmware. |
| Firmware files | The downloaded images must match the package checksums. |
| Installation target | The installer verifies where it can write while preserving your running Creality firmware. |
| Written firmware | The installer reads back and verifies the installed files before selecting the next boot. |

## What if K2 Unlocked does not start?

Do not disconnect power while the installer is writing firmware.
After it has restarted the printer, allow several minutes for startup. If K2
Unlocked does not show anything on touchscreen, power-cycle the printer to
returning to your previous firmware.

If the previous firmware does not return, follow the
[compatibility guide's recovery steps](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/user-guide/kernel-compatibility.md#recovery).
Recovery is not guaranteed in every failure case.

## Before you begin

> [!WARNING]
> Install at your own risk. Installation can cause printer damage or data loss,
> and recovery is not guaranteed. The firmware is provided “as is,” without
> warranty to the extent permitted by applicable law. Read the installer's
> warning before accepting it.

- Complete the compatibility check when required above.
- Finish any print, turn all heaters off, and let the printer cool.
- Connect over SSH as `root`, with Internet access from the printer to GitHub.
  For SSH setup, see the [compatibility-check guide](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/user-guide/kernel-compatibility.md).

## Set up the installation

Paste this command into the printer's SSH session. It downloads the setup tool,
then downloads, verifies, and unpacks the latest public stable firmware:

```sh
umask 077 && mkdir -p /mnt/UDISK/k2-unlocked && cd /mnt/UDISK/k2-unlocked &&
  python3 -c "from urllib.request import urlretrieve; urlretrieve('https://raw.githubusercontent.com/carmanspb/k2-unlocked/main/installer/setup.py', 'setup.py')" &&
  python3 setup.py
```

Wait for **Firmware downloaded and verified**. Setup does not select drafts,
alpha, beta, or other prerelease firmware. If no public stable release is
available, it stops. Nothing has been installed on the printer at this point.

If the `firmware` download folder already exists, setup stops without replacing
it. Keep those files and check whether an earlier installation still needs to
be completed.

## Start a one-time installation

Enter the downloaded firmware folder and start the recommended installation:

```sh
cd /mnt/UDISK/k2-unlocked/firmware && python3 k2-install.py --boot-once
```

Read the warning and enter the acknowledgment exactly as shown. The installer
checks the package, writes and verifies K2 Unlocked, and restarts the printer
into it once. Leave power connected until installation finishes.

Your previous firmware remains the default while you try K2 Unlocked.

## Check K2 Unlocked

After startup,check the touchscreen, finish first time setup wizard, check web interface, network connection,
camera, and the features you use, try printing a benchy. Reconnect over SSH if needed.

If you want to keep using K2 Unlocked, continue below. Otherwise, restart the
printer to return to your previous default firmware. If startup fails, use
[What if K2 Unlocked does not start?](#what-if-k2-unlocked-does-not-start).

## Make K2 Unlocked the default

Open the firmware selector:

```sh
python3 /mnt/UDISK/.k2-unlocked/tools/k2-switch.py
```

Choose the entry labeled **K2 Unlocked**. The menu shows which firmware is
running and which is the default. Wait for confirmation that the default has
changed. Then choose **1. Reboot now** or **2. Reboot later**.

Choosing 1 restarts the printer. Choosing 2 leaves it running, with K2 Unlocked
saved as the default for the next restart. Ctrl+C exits without rebooting and
also keeps that selection.

After restarting, confirm that K2 Unlocked starts again. It is now your default firmware.
To return to Creality later, see [Switch between K2 Unlocked and Creality](switch-firmware.md).

## Install without a one-time trial

From the downloaded firmware folder, `python3 k2-install.py --install` installs
K2 Unlocked, makes it the default, and restarts the printer. It skips the trial.
Starting with `--boot-once` is recommended, especially for your first installation.
