# Register Creality Cloud

Make sure printer is connected to the network and Creality Bridge is enabled.

>[!TIP]
>For local printing alone, see [Creality Print on your network](../features/10-creality-bridge/02-bridge.md#find-the-printer-on-your-local-network).

## 1. Export and upload the key

In Creality Cloud web or mobile app, use **Add Device → Raspberry Pi → Create Raspberry Pi → Download Key File**. Keep the `.tk` file private.

- **Fluidd**. Open **Configuration → Configuration Files**.
- **Mainsail**. Open **Machine → Config Files**.

Open **k2-unlocked-services** folder and upload the original file next to `creality-bridge.cfg`.

[![Fluidd Configuration Files open in k2-unlocked-services with an example .tk file beside creality-bridge.cfg](../images/guides/fluidd-bridge-folder.png)](../images/guides/fluidd-bridge-folder.png)
[![Mainsail Config Files showing the k2-unlocked-services path and an example .tk file](../images/guides/mainsail-bridge-folder.png)](../images/guides/mainsail-bridge-folder.png)
{: .k2-image-gallery }



## 2. Register on the printer

Open **Settings → Features → Creality Bridge**. Turn on **Creality Bridge**, then tap **Register with Creality Cloud**.

![Creality Bridge screen with the Register with Creality Cloud button](../images/bridge-register.png)

## 3. Enable Cloud and check the device

Turn on **Creality Cloud**, give the printer a few minutes to connect, then refresh the Creality Cloud app device list and check that the printer appears. If registration is saved but the app cannot find the printer, check the **Creality Cloud** switch and the account used to create the key before retrying.

![Creality Bridge screen showing the Creality Cloud registration scudded ](../images/guides/cloud-success.png)
)
![Creality Bridge screen showing the Creality Cloud switch enabled](../images/guides/bridge-cloud-on.png)


