# K2 Pro hardware support

**K2 Pro (F012)** · [All models](Printer-compatibility.md) · [K2 Plus hardware](K2-Plus-hardware.md)

The K2 Pro has completed basic boot checks. Printing and everyday printer functions still need testing. Check the Wi-Fi rows before you rely on a wireless connection.

The `CR0CN200400C10` mainboard uses the K2 Pro device tree. Creality supplies different firmware images for the G32 and G50 main controllers. A successful boot only verifies the Linux side of the board.

**Minimum stock Creality firmware for the development installer** · 1.1.8.0. Check the version on the printer before installing.

## Hardware variants

**Built-in** means the kernel includes the driver. **Module** means the platform loads a separate driver. For components with their own firmware, the kernel provides the connection and Klipper handles communication.

For the LCD, match the full value after `lcm_id=` in the stock boot arguments. Both Pro displays use MIPI DSI and need different startup commands.

**Verification status**　🟢 Verified　 🟡 Pending verification　 🟠 Partial support　 🔴 Unavailable or disabled

| Component | Hardware or firmware variant | Kernel support | Loading and verification |
| --- | --- | --- | --- |
| LCD | `st7701_9bit_mipi_tjc_480_800` | Built-in, MIPI DSI | 🟡 Pending · Automatic selection. |
| LCD | `nv3049_mipi_tjc39_480_800` | Built-in, MIPI DSI | 🟡 Pending · Automatic selection. |
| Touchscreen | Goodix GT9xx at `0x14` | Built-in, Goodix GT911 | 🟡 Pending · The compatibility check asks you to tap five targets. |
| Mainboard | `CR0CN200400C10` | K2 Pro device tree | 🟠 Partial · Basic boot checks completed. Printing still needs verification. |
| Main MCU | `120_G32`, firmware `003` | Built-in UART | 🟡 Pending · Klipper uses `ttyS2`. |
| Main MCU | `120_G50`, firmware `005` | Built-in UART | 🟡 Pending · Klipper uses `ttyS2`. |
| Nozzle MCU | `130_G30`, firmware `021` | Built-in UART | 🟡 Pending · Klipper uses `ttyS3`. |
| Nozzle MCU | `130_G50`, firmware `025` | Built-in UART | 🟡 Pending · Klipper uses `ttyS3`. |
| Closed-loop motors | `021_C30`, `022_C30`, `023_C30` with firmware `002.081` | Built-in UART | 🟡 Pending · Klipper communicates over RS-485. Calibration needs verification on each revision. |
| Belt controller | `023_C03`, firmware `001` | Built-in UART | 🔴 Disabled · The Pro profile leaves automatic belt tensioning disabled. |
| RFID reader | `010_G21`, firmware `010` | Built-in UART | 🟡 Pending · Uses RS-485 and pin PA5. |
| Wi-Fi | AIC8800DC | SDIO built in, separate driver modules | 🟡 Pending · The development build selects the driver by SDIO ID. Use Ethernet for testing. |
| Wi-Fi | AIC8800D80 | SDIO built in, separate driver modules | 🟡 Pending · The development build selects the driver by SDIO ID. Use Ethernet for testing. |
| Ethernet | RMII | Built-in, `dwmac-sun8i` | 🟡 Pending · Automatic detection. Check the wired connection on your printer. |
| Chamber camera | UnionImage CCX1F4013 | Built-in USB video | 🟡 Pending · Creality bundles this firmware. The driver checks for H.264 at 720p and 15 FPS on the chamber port. |
| Chamber camera | `STD-8126V2` | Built-in USB video | 🟡 Pending · Creality has a Pro profile for this camera. The same 720p check applies. |
| Nozzle camera | USB `32e6:9221` on hub port `1.2`, if fitted | Built-in USB video | 🟡 Pending · Automatic mapping to `/dev/k2-nozzle-camera`. Streaming stays off. |
| CFS | `G30`, firmware 150 | Built-in UART | 🟡 Pending · Klipper handles communication. |
| CFS | `G32`, firmware 153 | Built-in UART | 🟡 Pending · Klipper handles communication. |
| CFS | `G31`, firmware 236, 238 | Built-in UART | 🟠 Partial · Klipper handles communication. Drying functions still need testing. |
| CFS | `G51`, firmware 237, 238 | Built-in UART | 🟠 Partial · Klipper handles communication. Drying functions still need testing. |
| Storage | eMMC with A/B firmware slots | Built-in MMC | 🟡 Pending · The compatibility check verifies both slots. |
| USB probe | Cartographer | Built-in CDC ACM | 🟡 Pending · One matching probe with a serial number gets `/dev/k2-cartographer`. See [Cartographer setup](../guides/08-cartographer.md). |

## Check your printer

[Run the compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and tap each of the five targets as it appears. When you [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml), paste the generated hardware report if available and tell us which taps registered and whether you used Ethernet or Wi-Fi.
