# Base K2 hardware support

Kernel support for the base Creality K2 is in development. Installation of
K2 Unlocked is not supported on this model yet.

## Hardware variants

I use Scribbler to emulate printer hardware and verify kernel and driver compatibility. [Check it out on GitHub](https://github.com/destinal/scribbler). I haven't run these checks for the base K2 yet.

**Test results** show what I verified. **User reports** show what owners reported for that variant. I update the table as I review [compatibility reports](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| Mainboard | `CR0CN200400C10`, default F021 profile | In development | 🟠 Scribbler booted the Pro device tree. Native K2 boot pending. | 🟡 Awaiting user results |
| Mainboard | `CR0CN200400C10`, structure 1 | In development | 🟠 Same kernel path. Z switch and heater settings differ in stock firmware. | 🟡 Awaiting user results |
| LCD | ST7701 MIPI DSI, 480 × 800 | Shared Pro driver | 🔵 Driver and framebuffer loaded with the Pro device tree. | 🟡 Awaiting user results |
| LCD | NV3049 MIPI DSI, 480 × 800 | Shared firmware candidate | 🔵 Driver and framebuffer loaded. Panel use on K2 unconfirmed. | 🟡 Awaiting user results |
| Touchscreen | Goodix GT9xx at `0x14` | Shared Pro driver | 🔵 Goodix input registered in emulation. | 🟡 Awaiting user results |
| Touchscreen | TLSC6x at `0x2e` | Stock firmware candidate only | 🔴 Missing from the Pro device tree. Physical fitting unconfirmed. | 🟡 Awaiting user results |
| Main MCU | `ttyS2` | Built-in UART | 🔵 Sent data through the shared serial interface. | 🟡 Awaiting user results |
| Nozzle MCU | `ttyS3` | Built-in UART | 🔵 Sent data through the shared serial interface. | 🟡 Awaiting user results |
| Motor controllers | RS-485 on `ttyS5` | Built-in UART | 🔵 Read simulated motor versions. Motion unverified. | 🟡 Awaiting user results |
| Z alignment | Main MCU pin `PA15` in the default profile | MCU configuration | 🟠 Modelled with and without the switch. Physical fitting unconfirmed. | 🟡 Awaiting user results |
| Bed heater | Different control settings for structure 1 | MCU configuration | 🟠 Stock settings compared. Heating requires a printer. | 🟡 Awaiting user results |
| CFS | G30 150 and G32 153 | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| Wi-Fi | AIC8800DC | Shared firmware candidate | 🔵 SDIO ID matched packaged drivers. Connection unverified. | 🟡 Awaiting user results |
| Wi-Fi | AIC8800D80 | Shared firmware candidate | 🔵 SDIO ID matched packaged drivers. Connection unverified. | 🟡 Awaiting user results |
| Ethernet | RMII | Shared Pro driver | 🔵 Driver registered `eth0`. Physical link unverified. | 🟡 Awaiting user results |
| Chamber camera | H.264 on the dedicated USB port | Shared USB video driver | 🟠 Shared Pro path streamed synthetic video. K2 camera ID unconfirmed. | 🟡 Awaiting user results |
| Storage | eMMC | Shared MMC driver | 🔵 Read data from emulated eMMC. Slot switching unverified. | 🟡 Awaiting user results |
| USB probe | CDC ACM | Shared USB driver | 🔵 Generic serial device detected on hub port `1.1`. | 🟡 Awaiting user results |
| Kernel and installation | Base K2 (F021) | Unavailable | 🔴 Hardware reports only. No kernel trial or installation. | 🔴 No support yet |

Stock 1.1.8.9 includes a second board profile, `F021_CR0CN200400C10_1`. Bundled firmware versions can differ from the connected hardware.

## Share a read-only report

On any stock version, use the [read-only report instructions](../faq/09-hardware-report.md).

Please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml). Choose **Inventory only** and **Read-only hardware report**. I update this table as I review reports from base K2 owners.
