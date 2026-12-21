# Connect Creality Print or Creality Cloud

Use **Creality Print** on your local network for desktop access. Enable **Creality Cloud** separately if you want remote access through Creality’s account service. Fluidd and Mainsail are available through the [touchscreen software settings](../01-touchscreen/31-touchscreen-software-settings.md).

## Find the printer on your local network

This LAN procedure is documented for K2 Plus. Use Fluidd, Mainsail, or the touchscreen to map spools for multicolor jobs.

1. Connect your computer and printer to the same local network.
2. On the touchscreen, open **Settings → Features → Creality Bridge**. Turn on **Creality Bridge** and **Creality Print**.
3. In Creality Print, open **Device → Add Printer** and scan the local network. Select your printer. See Creality’s [K2 Plus scan-to-add instructions](https://wiki.creality.com/en/software/6-0/multi-color-printing).
4. If scanning misses it, check the printer’s LAN address and try adding it by IP. Discovery depends on the active printer interface and network. Guest Wi-Fi or client isolation can prevent the devices from reaching each other.

## Register for remote access

1. In the Creality Cloud app, tap **Add Device → Raspberry Pi → Create Raspberry Pi**, then **Download Key File**. Keep the exported `.tk` file private.
2. In Fluidd, open **Configuration → Configuration Files**. In Mainsail, open **Machine → Config Files**. Open **k2-unlocked-services** and upload the original `.tk` file beside `creality-bridge.cfg`.
3. On the touchscreen, open **Settings → Features → Creality Bridge** and turn on **Creality Bridge**. Tap **Register with Creality Cloud**. Wait for **Delete Creality Cloud registration** to appear. Bridge removes the uploaded key after saving registration.
4. Turn on **Creality Cloud** and refresh the device list in the app to check that the printer appears. If registration cannot find the file, check that the folder contains exactly one `.tk` file, then close and reopen the Bridge page and retry.

![Creality Bridge settings with separate Creality Print and Creality Cloud switches and the registration button](../../images/bridge-register.png)

Turning off **Creality Cloud** keeps the registration. The app refresh and device appearance still need verification against the selected release and Creality client. Wait for the registration button to change.

[What each Bridge mode supports](overview.md) · [Owner guides](../../guides/overview.md) · [First-run recovery](../../faq/first-run-recovery.md)
