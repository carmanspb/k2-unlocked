# Connect Creality Print or Creality Cloud

## Find the printer on your local network

On the documented K2 Plus LAN path, turn on **Creality Bridge** and **Creality Print** in the touchscreen's Bridge settings. In Creality Print, scan for the printer from **Device → Add Printer** on the same network. See Creality's [scan-to-add instructions](https://wiki.creality.com/en/software/6-0/multi-color-printing) for the standard desktop steps.

For a multicolour job, Creality Bridge passes [spool assignments](../04-multicolor/04-multicolor-print.md) from Creality Print or OrcaSlicer’s CrealityPrint connection to Klipper. Each assignment applies to the file you send.

## Register for remote access

The [Creality Cloud registration guide](../../guides/04-registration.md) shows how to export the key, upload it through Fluidd or Mainsail, register at the printer, and enable Cloud. Keep the key private. Once registration succeeds, Bridge removes the uploaded file.

| Before registering | Registration saved |
| --- | --- |
| ![Bridge settings offering to register with Creality Cloud](../../images/bridge-register.png) | ![Bridge settings offering to delete the saved registration](../../images/guides/bridge-registered.png) |

*Bridge demo screenshots. They show the printer-side change, not the Cloud device list.*

[Choose the local or cloud mode](01-bridge-modes.md) · [Check the chamber view](../09-camera/overview.md)
