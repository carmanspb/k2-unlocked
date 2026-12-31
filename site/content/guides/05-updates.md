# Updating K2 Unlocked

There are two ways to update K2 Unlocked. Most updates do not require installing the firmware again.

| What is changing? | How to update |
| --- | --- |
| K2 Unlocked apps, services or printer configuration | [Package updates](#package-updates) |
| Kernel, Alpine Linux, Platform version or eligible full release across selected channels | [Full firmware upgrade](#full-firmware-upgrades) |

## Package updates

### From the touchscreen

1. When the printer is idle, open **Settings → System → Software updates**. Tap the refresh icon at the top to check for available updates.

   ![Software updates screen with Package updates and Review changes](../images/features/software-updates.png)

2. Open **Package updates – Review changes**. Review the new versions and tap individual entries for their release notes.

   ![Package updates review with grouped releases and the Update button](../images/features/package-review.png)

3. Tap **Update** and wait for **Packages have been updated**. If prompted to restart the printer, do so before starting another print. If the update fails, the touchscreen displays the failure once. Check the installed versions before retrying.

   ![Packages have been updated confirmation](../images/features/packages-updated.png)

Optional: enable **Update packages automatically**. It is off by default. It applies only to package updates, not firmware upgrades. Existing preferences are retained during an upgrade.

### From SSH

[Connect over SSH](06-ssh.md) as root. Keep the printer idle, turn off heaters, and make sure nobody starts a print or another update while you run these commands:

```sh
apk --repositories-file /etc/apk/k2-unlocked.repositories update
apk --repositories-file /etc/apk/k2-unlocked.repositories upgrade 'k2-*'
```

The repository file is already configured for your installed K2 Unlocked Platform and release channel. Keep the quotes around `k2-*`. APK updates installed K2 packages and required dependencies, not your entire Alpine system.

> [!NOTE]
> SSH uses APK directly. It does not perform the touchscreen updater’s coordinated service and idle checks. It also won't automatically add a newly introduced K2 package unless required by a dependency. Use the touchscreen for those changes.

## Full firmware upgrades

### Option 1. From K2 Unlocked

When an eligible newer firmware is available, **Settings → System → Software updates** shows **Firmware upgrade available**. The selected firmware release channel determines which firmware releases you can be offered; package updates continue to use the installed firmware’s package feed.

Unload filament, wait for the printer to cool, and make sure it is idle. Open the offer and review the release notes, including the individual component notes. Tap **Upgrade firmware** to close the notes and open the confirmation, then tap **Upgrade**. If **Check filament** appears, tap **Go to Filament** and unload before retrying. Older firmware versions show **Update firmware** and **Update** instead.

![Confirmation before starting a full firmware upgrade](../images/features/firmware-confirmation.png)

The updater checks the downloads and loads the new kernel with its installer into RAM. It checks that the kernel is running on the expected hardware before replacing firmware. It saves your printer configuration and makes Creality the default boot firmware as a fallback **before** writing the K2 Unlocked slot. It then verifies the writes and boots K2 Unlocked once.

During installation, the upgrade screen shows five stages: **Checking compatibility**, **Preparing firmware**, **Writing firmware**, **Verifying firmware**, and **Restarting printer**. Writing and verifying show progress for the image being processed. After a confirmed restart, the touchscreen shows the installed version and **Firmware upgraded.**

If the touchscreen reports **Firmware download failed**, check your connection and retry. If it reports **Firmware upgrade failed** or **Firmware upgrade incomplete**, follow the on-screen reporting instruction.

Keep the printer powered on throughout. If the new firmware starts and passes its startup checks, the installer restores your previous default boot selection. If it fails after Creality was selected as the fallback, Creality remains the default. Recovery is not guaranteed in every failure case. If RAM maintenance reports a failure, follow its power-cycle instruction and save the indicated report from UDISK if available.

A full upgrade applies the new firmware’s defaults and replaces the old K2 writable filesystem. It retains supported hardware settings, calibration, basic preferences and shared files including G-code and timelapses. Extra apps you installed yourself need reinstalling. Your archived configuration is available in **Configuration Files → backups**.

### Option 2. From Creality

If the touchscreen doesn't offer the upgrade, or you prefer to upgrade from stock firmware:

1. [Switch to Creality](10-switch-firmware.md).
2. For a new kernel, run the [compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) before you install.
3. [Install the latest compatible K2 Unlocked firmware and boot it once](../get-k2-unlocked/02-install.md). Check that it works, then [make it the default](../get-k2-unlocked/03-make-default.md).

*Screenshots use touchscreen demo data from an earlier version; button labels can differ.*
