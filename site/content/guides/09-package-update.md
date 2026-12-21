# Review and verify a package update

Start with an idle printer on a build that offers the K2 System updater. Read the notes for the offered release and check that it applies to your installed Platform generation.

## Check the offer and review the plan

Open **Settings → System → Software updates** and tap the refresh control. If **Package updates** is available, open **Review changes**. Check the offered versions, companion packages, and release notes before selecting **Update**.

![Software updates screen showing package changes ready for review](../images/touchscreen/package-review.png)

*Touchscreen simulator capture. Review the package offer before applying it.*

If the screen offers **Firmware update available** for a kernel or Platform change, use the [full firmware upgrade path](08-updates.md#full-firmware-upgrades). If no package plan appears, or the printer reports a busy or failed check, review the reported state and retry only once the printer is idle. Do not select a different feed to force an offer.

## Confirm the result

Wait for the transaction and any affected service restart to finish. If the screen reconnects, return to **Software updates** and read the result. Check **Installed software** for the versions you expected. If the screen reports failure, keep the exact message and leave any remaining changes for the supported updater.

![Software updates screen reporting the result of a package update](../images/touchscreen/packages-updated.png)

*Touchscreen simulator capture. Use the result screen and installed versions to confirm the change. This capture does not verify a live package transaction.*

[Update methods and SSH check](08-updates.md) · [All guides](overview.md)
