# K2 Plus hardware support

 [All models](Printer-compatibility.md) · [K2 Pro hardware](K2-Pro-hardware.md) · [Base K2 hardware](K2-hardware.md)

Creality uses different parts in printers sold under the same model name. The K2 Unlocked kernel includes support for most of the documented components. Some variants still need compatibility reports from users.

> [!NOTE]
> The **reference K2 Plus** is *my* printer I use for boot and print tests. It has a `CR0CN240319C13` mainboard (structure 0) and a GC9503CV UE display.
> Creality selects the same printer configuration for the C10 and C14 boards listed below.

> [!NOTE]
> Minimum supported stock K2 Plus Creality firmware · 1.1.5.5.

The table below tracks hardware support during development and compatibility reports from printer owners.

**You don’t need to take your printer apart.** To identify your hardware, [run a read-only hardware report](../faq/09-hardware-report.md). The [compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and the installation setup also generate this report automatically.

## Hardware variants

**Built-in** drivers are part of the kernel. **Modules** load separately.

I use Scribbler to emulate printer hardware and verify kernel and driver compatibility. [Check it out on GitHub](https://github.com/destinal/scribbler).

**Test results** show what I verified. **User reports** include my reference K2 Plus. 🟢 Works applies to the function tested. I update the table as I review [compatibility reports](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

🟢 **Physical printer** · 🔵 **Emulation** · 🟠 **Partial support** · 🔴 **Unavailable or disabled**

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| LCD | `gc9503cv_ue_480_800` | Built-in, RGB with SPI | 🟢 Verified on the reference K2 Plus. | 🟢 Works |
| LCD | `st7701_9bit_spi_tjc_480_800` | Built-in, RGB with SPI | 🔵 Driver and framebuffer loaded. | 🟡 Awaiting user results |
| LCD | `st7701_9bit_spi_tjc_lc_480_800` | Built-in, RGB with SPI | 🔵 Driver and framebuffer loaded. | 🟡 Awaiting user results |
| LCD | `st7701_9bit_spi_tjc_lc6_480_800` | Built-in, RGB with SPI | 🔵 Driver and framebuffer loaded. | 🟡 Awaiting user results |
| LCD | `st7701_9bit_spi_dc_480_800` | Built-in, RGB with SPI | 🔵 Driver and framebuffer loaded. | [5.3.2 blocked installation on two printers](https://github.com/carmanspb/k2-unlocked/issues/231). |
| Touchscreen | Goodix GT9xx at `0x14` | Built-in, Goodix GT911 | 🟢 GT911 detected and registered for input. | 🟢 Works |
| Mainboard | `CR0CN240319C13`, structure 0 | K2 Plus device tree | 🟢 Boot and print tests passed. | 🟢 Works |
| Mainboard | `CR0CN240110C10`, structure 0 | K2 Plus device tree | 🔵 Shared Plus device tree booted. Board revision unconfirmed. | 🟡 Awaiting user results |
| Mainboard | `CR0CN240319C14`, structure 0 | K2 Plus device tree | 🔵 Shared Plus device tree booted. Board revision unconfirmed. | 🟡 Awaiting user results |
| Main MCU | `140_G32`, firmware `022` | Built-in UART | 🟢 Klipper connected on `ttyS2`. 🔵 With the `130_G30` nozzle MCU, Klipper homed with and without a simulated CFS. The external-spool print passed pause, resume and cancellation checks. | 🟢 Works |
| Nozzle MCU | `130_G30`, firmware `021` | Built-in UART | 🟢 Klipper connected on `ttyS3`. 🔵 The original nozzle firmware ran during heating and contact probing. Mesh accuracy remains unverified. | 🟢 Works |
| Closed-loop motors | `021_C30`, `022_C30`, `023_C30` with firmware `002.081` | Built-in UART | 🟢 Motion verified during prints. Exact motor revisions unconfirmed. | 🟢 Works |
| Belt controller | `023_C03`, firmware `001` | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| RFID reader | `010_G21`, firmware `009` or `010` | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| Wi-Fi | AP6256 / BCM43456 | Module, `brcmfmac` | 🟢 Connected over Wi-Fi. | 🟢 Works |
| Wi-Fi | AP6212A / BCM43438 | Module, `brcmfmac` | 🔵 SDIO ID matched the driver. Automatic selection awaits printer verification. | 🟡 Awaiting user results |
| Ethernet | RMII | Built-in, `dwmac-sun8i` | 🟢 100 Mbps link established. | 🟢 Works |
| Chamber camera | USB `1d6c:0103` | Built-in USB video | 🟢 Detected and streamed video. | 🟢 Works |
| Nozzle camera | XWF-1080p6, USB `32e6:9221` on hub port `1.2` | Built-in USB video | 🟢 USB video driver loaded. Streaming disabled. | 🟢 Works |
| CFS | `G30`, firmware 142 | Built-in UART | 🔵 Read simulated firmware IDs over RS-485. | 🟡 Awaiting user results |
| CFS | `G30`, firmware 150 | Built-in UART | 🔵 Original firmware switched from slot A to B during a virtual print. | 🟡 Awaiting user results |
| CFS | `G32`, firmware 142 and 152 | Built-in UART | 🔵 Read simulated firmware IDs over RS-485. | 🟡 Awaiting user results |
| CFS | `G32`, firmware 153 | Built-in UART | 🔵 Original firmware switched from slot A to B during a virtual print. | 🟡 Awaiting user results |
| CFS | `G31`, firmware 221, 222, 236, 239 | Built-in UART · Partial support | 🟠 Read simulated firmware versions. Drying requires a printer. | 🟡 Awaiting user results |
| CFS | `G51`, firmware 237, 239 | Built-in UART · Partial support | 🟠 Read simulated firmware versions. Drying requires a printer. | 🟡 Awaiting user results |
| Storage | eMMC with A/B firmware slots | Built-in MMC | 🟢 Boot and return to stock verified. | 🟢 Works |
| USB probe | [Cartographer](../guides/08-cartographer.md) | Built-in CDC ACM | 🟢 Klipper connected to the probe. | 🟢 Works |


## MCU information awaiting confirmation from K2 Plus owners

Creality’s K2 Plus downloads include firmware for the `130_G32` main MCU. Our reference printer uses the `140_G32`. We list the `130_G32` separately because no owner report has confirmed it in a retail K2 Plus.

We have no evidence that Creality used this controller only in prototypes, in the 330 mm configuration, or in a discontinued revision. The startup failure below applies to firmware `020` in Scribbler.

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| Main MCU | `130_G32`, firmware `020` | Built-in UART | 🔵 Data sent on `ttyS2`. 🔴 Klipper startup failed with and without a simulated CFS. Firmware `020` lacks the `safeDist` field for Z alignment. | 🟡 No confirmed owner reports |

## Check your printer

> [!TIP]
> If you only want to identify your hardware, [collect a read-only hardware report](../faq/09-hardware-report.md).

[Run the compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and tap each of the five targets as it appears.
If the screen stays blank or misses a tap, [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml). Paste the generated hardware report if available and describe what appeared on screen.
