# K2 Pro hardware support

**K2 Pro (F012)** · [All models](Printer-compatibility.md) · [K2 Plus hardware](K2-Plus-hardware.md) · [Base K2 hardware](K2-hardware.md)

Creality uses different parts in printers sold under the same model name. The K2 Unlocked kernel includes support for most of the documented components. Some variants still need testing or confirmation from owners.

> [!NOTE]
> **Minimum stock K2 Pro Creality firmware ** · 1.1.8.3.

## Hardware variants

**Built-in** drivers are part of the kernel. **Modules** load separately.

I use Scribbler to emulate printer hardware and verify kernel and driver compatibility. [Check it out on GitHub](https://github.com/destinal/scribbler).

**Test results** show what I verified. **User reports** show what owners reported for that variant. I update the table as I review [compatibility reports](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

🟢 **Physical printer** · 🔵 **Emulation** · 🟠 **Partial support** · 🔴 **Unavailable or disabled**

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| LCD | `st7701_9bit_mipi_tjc_480_800` | Built-in, MIPI DSI | 🔵 Driver and framebuffer loaded. | 🟡 Awaiting user results |
| LCD | `nv3049_mipi_tjc39_480_800` | Built-in, MIPI DSI | 🔵 Driver and framebuffer loaded. | 🟡 Awaiting user results |
| Touchscreen | Goodix GT9xx at `0x14` | Built-in, Goodix GT911 | 🔵 Goodix input registered. | 🟡 Awaiting user results |
| Mainboard | `CR0CN200400C10` | K2 Pro device tree | 🔵 Pro device tree booted to the storage check. | 🟡 Awaiting user results |
| Main MCU | `120_G32`, firmware `003` | Built-in UART | 🔵 Serial port only · `ttyS2`. | 🟡 Awaiting user results |
| Main MCU | `120_G50`, firmware `005` | Built-in UART | 🔵 Serial port only · `ttyS2`. | 🟡 Awaiting user results |
| Nozzle MCU | `130_G30`, firmware `021` | Built-in UART | 🔵 Serial port only · `ttyS3`. | 🟡 Awaiting user results |
| Nozzle MCU | `130_G50`, firmware `025` | Built-in UART | 🔵 Serial port only · `ttyS3`. | 🟡 Awaiting user results |
| Closed-loop motors | `021_C30`, `022_C30`, `023_C30` with firmware `002.081` | Built-in UART | 🔵 Serial port only · `ttyS5`. | 🟡 Awaiting user results |
| Belt controller | `023_C03`, firmware `001` | Built-in UART · Disabled in Pro profile | 🔴 Disabled. | 🟡 Awaiting user confirmation |
| RFID reader | `010_G21`, firmware `010` | Built-in UART | Untested | 🟡 Awaiting user results |
| Wi-Fi | AIC8800DC | SDIO built in, separate driver modules | 🔵 SDIO detection only. | 🟡 Awaiting user results |
| Wi-Fi | AIC8800D80 | SDIO built in, separate driver modules | Untested | 🟡 Awaiting user results |
| Ethernet | RMII | Built-in, `dwmac-sun8i` | Untested | 🟡 Awaiting user results |
| Chamber camera | UnionImage CCX1F4013 | Built-in USB video | 🔵 Chamber USB path only. | 🟡 Awaiting user results |
| Chamber camera | `STD-8126V2` | Built-in USB video | 🔵 Chamber USB path only. | 🟡 Awaiting user results |
| Nozzle camera | USB `32e6:9221` on hub port `1.2`, if fitted | Built-in USB video | 🔵 USB hub path only. | 🟡 Awaiting user results |
| CFS | `G30`, firmware 150 | Built-in UART | Untested | 🟡 Awaiting user results |
| CFS | `G32`, firmware 153 | Built-in UART | Untested | 🟡 Awaiting user results |
| CFS | `G31`, firmware 236, 238 | Built-in UART · Partial support | 🟠 Drying untested. | 🟡 Awaiting user results |
| CFS | `G51`, firmware 237, 238 | Built-in UART · Partial support | 🟠 Drying untested. | 🟡 Awaiting user results |
| Storage | eMMC with A/B firmware slots | Built-in MMC | Untested | 🟡 Awaiting user results |
| USB probe | [Cartographer](../guides/08-cartographer.md) | Built-in CDC ACM | Untested | 🟡 Awaiting user results |

## Check your printer
> [!TIP]
> If you only want to identify your hardware, [collect a read-only hardware report](../faq/09-hardware-report.md).

[Run the compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and tap each of the five targets as it appears. When you [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml), paste the generated hardware report if available and tell us which taps registered and whether you used Ethernet or Wi-Fi.
