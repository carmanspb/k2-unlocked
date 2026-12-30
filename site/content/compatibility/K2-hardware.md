# Base K2 hardware support

Kernel support for the base Creality K2 is in early development. Installation of K2 Unlocked is not supported on this model yet.

You can help by [running the compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and [sharing your results on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml), even if the check only generates a hardware report.

The table below tracks hardware support during development and compatibility reports from printer owners.

**You don’t need to take your printer apart.** To identify your hardware, [run a read-only hardware report](../faq/09-hardware-report.md). The [compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and the installation setup also generate this report automatically.

## Hardware variants

I use Scribbler to emulate printer hardware and verify kernel and driver compatibility. [Check it out on GitHub](https://github.com/destinal/scribbler).

**Test results** show what I verified. **User reports** record confirmed physical hardware tests, including developer kernel checks. A green confirmation applies only to the function tested, not a complete installation or print. I update the table as I review [compatibility reports](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

Kernel versions indicate the earliest confirmed test of the stated function, not the minimum supported version or a guarantee for other hardware combinations. These are K2 Unlocked kernel versions, not Creality firmware or distribution release numbers.

🟢 **Physical printer** · 🔵 **Emulation** · 🟠 **Partial support** · 🔴 **Unavailable or disabled**

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| LCD | `st7701_9bit_mipi_tjc_480_800` | Built-in, MIPI DSI | 🔵 Modeled display and input passed using the Base device tree and shared TJC panel model. | 🟡 [Driver enabled; visible display unverified · kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/309#issuecomment-8167141103) |
| LCD | `nv3049_mipi_tjc39_480_800` | Built-in, MIPI DSI | 🔵 [Modeled display and 5/5 touch targets passed on a development kernel](https://github.com/carmanspb/k2-unlocked-platform/pull/214). Use on retail printers remains unconfirmed. | 🟡 Awaiting user results |
| Touchscreen | Goodix GT9xx at `0x14` | Built-in, Goodix GT911 | 🔵 Input registered. Touch accuracy remains unverified. | 🟡 [Touchscreen found; input unverified · kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/309#issuecomment-8167141103) |
| Mainboard | `CR0CN200400C10`, structure 0 | K2 device tree | 🔵 Booted all four LCD and Wi-Fi combinations. | 🟢 [Confirmed by user (kernel boot) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/309#issuecomment-8167141103) |
| Mainboard | `CR0CN200400C10`, structure 1 | K2 device tree | 🔵 Booted all four LCD and Wi-Fi combinations. | 🟡 Awaiting user results |
| Main MCU | `ttyS2` | Built-in UART | 🔵 Sent serial data. MCU firmware unverified. | 🟡 Awaiting user results |
| Nozzle MCU | `ttyS3` | Built-in UART | 🔵 Sent serial data. MCU firmware unverified. | 🟡 Awaiting user results |
| Motor controllers | `021_C30`, `022_C30`, `023_C30` with firmware `002.081` | Built-in UART | 🔵 Read simulated versions over RS-485 on `ttyS5`. Motion unverified. | 🟡 Awaiting user results |
| Z alignment | Structure 0 uses `PA15`. Structure 1 disables alignment. | MCU configuration | 🟠 Checked both stock profiles. Switch operation unverified. | 🟡 Awaiting user results |
| Bed heater | Control settings vary by structure | MCU configuration | 🟠 Compared stock settings. Heating requires a printer. | 🟡 Awaiting user results |
| CFS | G30 firmware 150 and G32 firmware 153 | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| Wi-Fi | AIC8800DC | SDIO built in, separate driver modules | 🔵 Actual DC driver registered in emulation. Connection unverified. | 🟡 [Driver unbound · kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/309#issuecomment-8167141103) |
| Wi-Fi | AIC8800D80 | SDIO built in, separate driver modules | 🔵 [Actual D80 U02 driver and firmware bootstrap registered in emulation](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/provisional/aic8800d80-u02-evidence.md). Connection unverified. | 🟡 Awaiting user results |
| Ethernet | RMII | Built-in, `dwmac-sun8i` | 🔵 Driver registered `eth0`. Physical link unverified. | 🟡 Awaiting user results |
| Chamber camera | `STD-8126V1`, USB `1d6c:0103` (H.264 on the dedicated USB port) | Built-in USB video driver | 🔵 Streamed simulated video with interrupt batching limited to the chamber port. Exact camera revision unverified in emulation. | 🟢 [Confirmed by user (camera capture) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/309#issuecomment-8167141103) |
| Storage | eMMC with A/B firmware slots, reported `DG4008` | Built-in MMC | 🔵 Emulated read-only eMMC and UDISK passed. Physical partition layout and slot switching are outside that test. | 🟢 [Confirmed by user (UDISK and slot recovery) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/309#issuecomment-8167141103) |
| USB probe | CDC ACM | Built-in USB serial driver | 🔵 Detected a generic serial device on hub port `1.1`. | 🟡 Awaiting user results |
| Compatibility check | Base K2 (F021) | One-time kernel trial on [supported stock firmware](Printer-compatibility.md#minimum-stock-creality-firmware) | 🔵 Both panels reached the K2 device tree checkpoint. Both startup logs were recovered. | 🟡 [Inconclusive · kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/309#issuecomment-8167141103) |

A [stock-only hardware report](https://github.com/carmanspb/k2-unlocked/issues/282) also identifies a chamber camera `CCX2F4013`, USB `a108:2240`; that variant remains unverified in K2 Unlocked.

Stock 1.1.8.9 includes a second board profile, `F021_CR0CN200400C10_1`. Bundled firmware versions can differ from the connected hardware.

## Touchscreen awaiting confirmation from base K2 owners

All five base K2 firmware versions we checked, from 1.1.0.66 to 1.1.8.9, list both Goodix and TLSC6x. Creality includes startup entries for both drivers.

Our reference K2 Plus shows why this matters. Goodix handled touch input at `0x14`, while the stock firmware also listed TLSC6x at `0x2e` as **unbound**. That means no driver attached to that entry. A printer can list both options even when only one controller is fitted.

We haven’t received a report confirming TLSC6x on a base K2. We also have no evidence that Creality reserved it for prototypes or discontinued revisions. If your report lists TLSC6x, please include the **Touch input registered** and **I2C** lines when you share it.

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| Touchscreen | TLSC6x at `0x2e` | No driver configured in K2 Unlocked | 🟡 Touch input unverified | 🟡 No confirmed owner reports |

## Share your results

On any stock version, use the [read-only report instructions](../faq/09-hardware-report.md).

Please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml). If you ran the kernel trial, include the result even if it failed. For a read-only report, choose **Inventory only** and **Read-only hardware report**. I update this table as I review reports from base K2 owners.
