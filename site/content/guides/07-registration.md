# Register Creality Cloud

Start with K2 Unlocked online, the Creality Bridge service available, and access to your printer from Fluidd or Mainsail. For local printing alone, see [Creality Print on your network](../features/10-creality-bridge/02-bridge.md#find-the-printer-on-your-local-network).

## Export and upload the key

In Creality Cloud, use **Add Device → Raspberry Pi → Create Raspberry Pi → Download Key File**. Keep the `.tk` file private.

- **Fluidd**. Open **Configuration → Configuration Files**.
- **Mainsail**. Open **Machine → Config Files**.

Open **k2-unlocked-services** and upload the original file next to `creality-bridge.cfg`. Keep the filename. If the service can’t find the file later, return here and check that the folder contains exactly one `.tk` file.

![Fluidd Configuration Files open in k2-unlocked-services with an example .tk file beside creality-bridge.cfg](../images/walkthroughs/fluidd-bridge-folder.png)

*Fluidd, simulated upload result. The breadcrumb and file row show where the key belongs.*

![Mainsail Config Files showing the k2-unlocked-services path and an example .tk file](../images/walkthroughs/mainsail-bridge-folder.png)

*Mainsail, simulated upload result. Check that the folder contains your original .tk file beside creality-bridge.cfg.*

## Register on the printer

Open **Settings → Features → Creality Bridge**. Turn on **Creality Bridge**, then tap **Register with Creality Cloud**.

![Creality Bridge screen with the Register with Creality Cloud button](../images/bridge-register.png)

*Bridge repository demo capture. Leave the Creality Cloud switch off until registration succeeds.*

Wait for **Delete Creality Cloud registration**. The button confirms registration has been saved. Bridge removes the uploaded key. If the button remains **Register with Creality Cloud**, check the upload location and reopen the Bridge page before retrying. Do not share or open the key when reporting an issue.

![Creality Bridge screen after registration showing Delete Creality Cloud registration](../images/walkthroughs/bridge-registered.png)

*Bridge repository demo capture. The saved-registration button is the confirmation on the printer.*

## Enable Cloud and check the device

Turn on **Creality Cloud**, then refresh the Creality Cloud app device list and check that the printer appears. If registration is saved but the app cannot find the printer, check the **Creality Cloud** switch and the account used to create the key before retrying.

![Creality Bridge screen showing the Creality Cloud switch enabled](../images/walkthroughs/bridge-cloud-on.png)

*Bridge repository demo capture. The enabled switch confirms the printer setting. A sanitized capture of the printer appearing in the cloud app is still missing.*

[Bridge settings and limitations](../features/10-creality-bridge/02-bridge.md) · [All guides](overview.md)
