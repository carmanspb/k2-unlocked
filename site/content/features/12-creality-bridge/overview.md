# K2 Creality Bridge

K2 Creality Bridge integrates Creality Print and Creality Cloud with K2 Unlocked. Both clients can monitor and control the printer, manage files and print jobs, operate the CFS, stream live video from [K2 Camera](../09-camera/overview.md) and access [time-lapse recordings](../11-timelapse/overview.md). Creality Print also provides [motion controls](../03-touchscreen/07-touchscreen-head-and-bed-movement.md) for homing the axes, moving the toolhead and raising or lowering the bed.

Separate [touchscreen settings](../03-touchscreen/30-touchscreen-creality-bridge.md) let Creality Print and Creality Cloud run independently or together.

## Creality Print integration {#creality-print}

> [!IMPORTANT]
> **Using Creality Print?** [Configure your slicer profile](../../guides/02-slicer-setup.md) before sending a job. The bridge can upload a file even if it contains stock `M8200` commands that K2 Unlocked rejects.

[File uploaded but the print won’t start (error 1000)?](../../faq/10-creality-print-start-error.md)

Creality Print discovers the printer on the local network without a Creality Cloud account. Its **Device** view shows live print progress, remaining time, temperatures and the current job preview. It also provides access to stored G-code files and print history.

Creality Print can send a sliced file directly to the printer, start a saved job and pass the [Calibrate before printing](../05-klipper/06-klipper-calibrate-before-printing.md) selection to K2 Klipper.

## Creality Cloud integration {#creality-cloud}

After [registration](../../guides/04-registration.md), Creality Cloud provides remote access to the printer. A Cloud job can transfer to the printer for later use or start printing after the download finishes. The app also shows file previews and material requirements for saved jobs and supports starting, renaming and deleting files on the printer.

Turning off Cloud access preserves the registration and leaves Creality Print available on the local network.

## Live print monitoring and controls

Both clients show changes in printer status and support pause, resume and cancel. During a print, both can adjust nozzle, bed and chamber temperatures, fan speeds, print speed and filament flow, and switch the chamber light on or off.

## CFS integration and multicolour printing

Creality Print and Creality Cloud share the [CFS inventory](../04-multicolor/01-multicolor-spools.md), including spool colours, material types and the active slot. Both support loading and unloading filament, refreshing [RFID tags](../04-multicolor/02-multicolor-rfid.md), editing spool details and managing automatic refill.

For [multicolour prints](../04-multicolor/04-multicolor-print.md), Bridge passes the selected spool assignments to K2 Klipper for that job. [OrcaSlicer](../04-multicolor/03-multicolor-slicer.md) also supports spool synchronisation and mapping through its CrealityPrint connection.

## Live camera viewing and time-lapse export

Bridge sets up the video connection for each client. [K2 Camera](../09-camera/overview.md#live-video) streams the chamber view and reserves a separate viewing slot for each active integration. Both clients can browse and export clips from the printer’s [time-lapse library](../11-timelapse/overview.md#recording-library).
