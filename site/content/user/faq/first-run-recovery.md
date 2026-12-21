# Recover a stalled first-run setup

During first run, the touchscreen checks services and applies your settings when you confirm the hardware choices. Hardware changes may restart Klipper once. Leave the printer idle while setup is working and keep clear of the printer during calibration.

## Check the printer from your browser

1. Open the printer’s address in Fluidd or Mainsail on the same network. Check whether Klipper reports ready, disconnected, or an error. Save the exact error before retrying.
2. If Klipper is still restarting, wait for it to become ready. If it reports a configuration error, fix only the setting identified by the error or collect the diagnostic details for support. Review settings already applied before repeating the wizard.
3. If Klipper needs a restart after you resolve the error, use the web UI’s Klipper restart control only when there is no active print or calibration and the printer is safe to restart. Wait for the web UI to report ready, then return to the touchscreen. If the wizard still does not proceed, record the stalled screen and backend error for support.

The touchscreen stores completion only after the wizard finishes. After a printer-control restart, the touchscreen can report **Setup interrupted** and return to the related setup step. Review that step before you retry. The manual restart and return path still need an offline simulator run against the selected release.

[First-run screens](../features/01-touchscreen/25-touchscreen-first-run-setup-and-calibration.md) · [Owner guides](../guides/overview.md) · [SSH](../guides/11-ssh.md)
