# Updating K2 Unlocked

There are two ways to update K2 Unlocked. Most updates do not require installing the firmware again.

| What is changing? | How to update |
| --- | --- |
| K2 Unlocked apps, services or printer configuration | [Package updates](#package-updates) |
| Kernel, boot compatibility or a new Platform generation | [Full firmware upgrade](#full-firmware-upgrades) |

## Package updates

### From the touchscreen

1. When the printer is idle, open **Settings → System → Software updates**. Tap the refresh icon at the top to check for available updates.

   ![Software updates screen with Package updates and Review changes](../images/touchscreen/software-updates.png)

2. Open **Package updates – Review changes**. Review the new versions and tap individual entries for their release notes.

   ![Package updates review with grouped releases and the Update button](../images/touchscreen/package-review.png)

3. Tap **Update** and wait for **Packages have been updated**. If prompted to restart the printer, do so before starting another print.

   ![Packages have been updated confirmation](../images/touchscreen/packages-updated.png)

If you prefer, enable **Update packages automatically**. It applies only to package updates, not full firmware changes.

### From SSH

[Connect over SSH](11-ssh.md) as root. Keep the printer idle, turn off heaters, and make sure nobody starts a print or another update while you run these commands:

```sh
apk --repositories-file /etc/apk/k2-unlocked.repositories update
apk --repositories-file /etc/apk/k2-unlocked.repositories upgrade 'k2-*'
```

The repository file is already configured for your installed K2 Unlocked Platform and release channel. Keep the quotes around `k2-*`. APK updates installed K2 packages and required dependencies, not your entire Alpine system.

> [!NOTE]
> SSH uses APK directly. It does not perform the touchscreen updater’s coordinated service and idle checks. It also won't automatically add a newly introduced K2 package unless required by a dependency. Use the touchscreen for those changes.

## Full firmware upgrades

### Option 1. From K2 Unlocked

When a newer compatible firmware with a different Platform or kernel is available, **Settings → System → Software updates** shows **Firmware update available**.

Unload filament, wait for the printer to cool, and make sure it is idle. Open the offer, review the release notes and tap **Update firmware**.

![Confirmation before starting a full firmware update](../images/touchscreen/firmware-confirmation.png)

The updater checks the downloads and loads the new kernel with its installer into RAM. It checks that the kernel is running on the expected hardware before replacing firmware. It saves your printer configuration and makes Creality the default boot firmware as a fallback **before** writing the K2 Unlocked slot. It then verifies the writes and boots K2 Unlocked once.

Keep the printer powered on throughout. If the new firmware starts and passes its startup checks, the installer restores your previous default boot selection. If it fails, the Creality slot remains the fallback. Recovery is not guaranteed in every failure case.

A full upgrade starts with fresh printer settings and replaces the old K2 writable filesystem; it keeps shared files including G-code and timelapses. Extra apps you installed yourself need reinstalling. Your archived configuration is available in **Configuration Files → backups**; see [Keep settings and files](10-storage.md).

### Option 2. From Creality

If the touchscreen doesn't offer the update, or you prefer to upgrade from stock firmware:

1. [Switch to Creality](16-switch-firmware.md).
2. For a new kernel, run the [compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) before you install.
3. [Install the latest compatible K2 Unlocked firmware and boot it once](../get-k2-unlocked/02-install.md). Check that it works, then [make it the default](../get-k2-unlocked/03-make-default.md).

*Screenshots use touchscreen demo data.*
