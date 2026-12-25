# K2 Plus hardware support

**K2 Plus (F008)** · [All models](Printer-compatibility.md) · [K2 Pro hardware](K2-Pro-hardware.md)

Owners have completed prints on several K2 Plus printers running K2 Unlocked. Creality has used several displays and controller boards in this model.

The **reference K2 Plus** is *my* printer I use for boot and print tests. It has a `CR0CN240319C13` mainboard (structure 0) and a GC9503CV UE display.
Creality selects the same printer configuration for the C10 and C14 boards listed below.

This table reflects compatibility checks and installation reports. Please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) to help me keep it up to date.

**Minimum stock Creality firmware for the development installer** · 1.1.5.5. Check the version on the printer before installing.

## Hardware variants

**Built-in** means the kernel includes the driver. **Module** means the platform loads a separate driver. For components with their own firmware, the kernel provides the connection and Klipper handles communication.


| Component | Hardware or firmware variant | Kernel support | Loading and verification |
| --- | --- | --- | --- |
| LCD | `gc9503cv_ue_480_800` | Built-in, RGB with SPI | Automatic selection. Tested on the reference K2 Plus. |
| LCD | `st7701_9bit_spi_tjc_480_800` | Built-in, RGB with SPI | Automatic selection, pending verification on real hardware. |
| LCD | `st7701_9bit_spi_tjc_lc_480_800` | Built-in, RGB with SPI | Automatic selection, pending verification on real hardware. |
| LCD | `st7701_9bit_spi_tjc_lc6_480_800` | Built-in, RGB with SPI | Automatic selection, pending verification on real hardware. |
| LCD | `st7701_9bit_spi_dc_480_800` | Built-in, RGB with SPI | Automatic selection, pending verification on real hardware. |
| Touchscreen | Goodix GT9xx at `0x14` | Built-in, Goodix GT911 | The compatibility check asks you to tap five targets. |
| Mainboard | `CR0CN240319C13`, structure 0 | K2 Plus device tree | Boot and print tests passed on this board with the GC9503CV UE display. |
| Mainboard | `CR0CN240110C10`, structure 0 | K2 Plus device tree | Same stock profile as C13. Pending verification on this board. |
| Mainboard | `CR0CN240319C14`, structure 0 | K2 Plus device tree | Same stock profile as C13. Pending verification on this board. |
| Main MCU | `130_G32`, firmware `020` | Built-in UART | Klipper uses `ttyS2`. Pending verification on this revision. |
| Main MCU | `140_G32`, firmware `022` | Built-in UART | Klipper uses `ttyS2`. Pending verification on this revision. |
| Nozzle MCU | `130_G30`, firmware `021` | Built-in UART | Klipper uses `ttyS3`. Pending verification on this revision. |
| Closed-loop motors | `021_C30`, `022_C30`, `023_C30` with firmware `002.081` | Built-in UART | Klipper communicates over RS-485. Calibration needs verification on each revision. |
| Belt controller | `023_C03`, firmware `001` | Built-in UART | Klipper controls X and Y tensioners over RS-485. Pending verification. |
| RFID reader | `010_G21`, firmware `009` or `010` | Built-in UART | Uses RS-485 and pin PA5. Pending verification. |
| Wi-Fi | AP6256 / BCM43456 | Module, `brcmfmac` | The platform loads the driver and checks the radio ID. |
| Wi-Fi | AP6212A / BCM43438 | Potential `brcmfmac` module support | Radio setup and calibration files still needed. |
| Ethernet | RMII | Built-in, `dwmac-sun8i` | Automatic detection. Check the wired connection on your printer. |
| Chamber camera | USB `1d6c:0103` | Built-in USB video | Automatic mapping to `/dev/k2-chamber-camera` prefers the dedicated USB controller. |
| Nozzle camera | XWF-1080p6, USB `32e6:9221` on hub port `1.2` | Built-in USB video | Automatic mapping to `/dev/k2-nozzle-camera`. Streaming stays off. Pending verification. |
| CFS | `G30`, firmware 142, 150 | Built-in UART | Klipper handles communication. Pending verification on each revision. |
| CFS | `G32`, firmware 142, 152, 153 | Built-in UART | Klipper handles communication. Pending verification on each revision. |
| CFS | `G31`, firmware 221, 222, 236, 239 | Built-in UART | Klipper handles communication. Drying functions still need testing. |
| CFS | `G51`, firmware 237, 239 | Built-in UART | Klipper handles communication. Drying functions still need testing. |
| Storage | eMMC with A/B firmware slots | Built-in MMC | The compatibility check verifies both slots. |
| USB probe | Cartographer | Built-in CDC ACM | One matching probe with a serial number gets `/dev/k2-cartographer`. See [Cartographer setup](../guides/08-cartographer.md). |

## Check your printer

[Run the compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and tap each of the five targets as it appears.
If the screen stays blank or misses a tap, [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml). Paste the generated hardware report if available and describe what appeared on screen.
