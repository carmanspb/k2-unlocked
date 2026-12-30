# K2 Pro hardware support

**K2 Pro (F012)** · [All models](Printer-compatibility.md) · [K2 Plus hardware](K2-Plus-hardware.md) · [Base K2 hardware](K2-hardware.md)

Creality uses different parts in printers sold under the same model name. The K2 Unlocked kernel includes support for most of the documented components. Some variants still need testing or confirmation from users.

> [!NOTE]
> Minimum supported stock K2 Pro Creality firmware · 1.1.8.3.

The table below tracks hardware support during development and compatibility reports from printer owners.

**You don’t need to take your printer apart.** To identify your hardware, [run a read-only hardware report](../faq/09-hardware-report.md). The [compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and the installation setup on supported models also generate this report automatically.

## Hardware variants

**Built-in** drivers are part of the kernel. **Modules** load separately.

I use Scribbler to emulate printer hardware and verify kernel and driver compatibility. [Check it out on GitHub](https://github.com/destinal/scribbler).

**Test results** show what I verified. **User reports** record confirmed physical hardware tests, including developer kernel checks. A green confirmation applies only to the function tested, not a complete installation or print. I update the table as I review [compatibility reports](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

Kernel versions indicate the earliest confirmed test of the stated function, not the minimum supported version or a guarantee for other hardware combinations. These are K2 Unlocked kernel versions, not Creality firmware or distribution release numbers.

🟢 **Physical printer** · 🔵 **Emulation** · 🟠 **Partial support** · 🔴 **Unavailable or disabled**

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| LCD | `st7701_9bit_mipi_tjc_480_800` | Built-in, MIPI DSI | 🔵 [Modeled display and 5/5 touch targets passed](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/confirmed/f012-tjc-profile.json). | 🟢 [Confirmed by user (visible display) · since kernel 2.0.3](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8161824801) |
| LCD | `nv3049_mipi_tjc39_480_800` | Built-in, MIPI DSI | 🔵 [Modeled display and 5/5 touch targets passed on a development kernel](https://github.com/carmanspb/k2-unlocked-platform/pull/214). | 🟡 Awaiting user results |
| Touchscreen | Goodix GT9xx at `0x14` | Built-in, Goodix GT911 | 🔵 Modeled 5/5 target taps passed on the TJC and NV3049 development fixtures. | 🟢 [Confirmed by user (5/5 touch targets) · since kernel 2.0.3](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8161824801) |
| Mainboard | `CR0CN200400C10` | K2 Pro device tree | 🔵 Pro device tree booted into the test environment. | 🟢 [Confirmed by user (kernel boot) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8124844941) |
| Main MCU | `120_G32`, firmware `003` | Built-in UART | 🔵 Klipper homed and printed from an external spool with both nozzle MCU variants. | 🟡 Awaiting user results |
| Main MCU | `120_G50`, firmware `005` | Built-in UART | 🔵 Klipper homed and printed from an external spool with both nozzle MCU variants. | 🟡 Awaiting user results |
| Nozzle MCU | `130_G30`, firmware `021` | Built-in UART | 🔵 With both main MCU variants, Klipper heated, paused, resumed and cancelled the print. | 🟡 Awaiting user results |
| Nozzle MCU | `130_G50`, firmware `025` | Built-in UART | 🔵 With both main MCU variants, Klipper heated, paused, resumed and cancelled the print. | 🟡 Awaiting user results |
| Closed-loop motors | `021_C30`, `022_C30`, `023_C30` with firmware `002.081` | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| RFID reader | `010_G21`, firmware `010` | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| Wi-Fi | AIC8800DC | SDIO built in, separate driver modules | 🔵 [Actual driver registered in emulation](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/confirmed/f012-c10-aic8800dc-evidence.md). Connection unverified. | 🟢 [Confirmed by user (driver registration) · since kernel 2.0.1](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8137134598) |
| Wi-Fi | AIC8800D80 | SDIO built in, separate driver modules | 🔵 [Actual driver and U02 firmware bootstrap registered in emulation](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/provisional/aic8800d80-u02-evidence.md). Connection unverified. | 🟡 Awaiting user results |
| Ethernet | RMII | Built-in, `dwmac-sun8i` | 🔵 Driver registered `eth0`. Physical link unverified. | 🟡 Awaiting user results |
| Chamber camera | UnionImage CCX1F4013 | Built-in USB video | 🔵 Synthetic 720p H.264 stream passed on the chamber port. | 🟡 Awaiting user results |
| Chamber camera | `CCX2F4013` | Built-in USB video | 🔵 Synthetic 720p H.264 stream passed on the chamber port. Exact camera revision unverified. | 🟡 [Stock inventory only; capture unverified](https://github.com/carmanspb/k2-unlocked/issues/287) |
| Chamber camera | `STD-8126V1`, USB `1d6c:0103` | Built-in USB video | 🔵 Synthetic 720p H.264 stream passed on the chamber port. Specific camera revision unverified in emulation. | 🟢 [Confirmed by user (camera capture) · since kernel 2.0.1](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8137134598) |
| Chamber camera | `STD-8126V2` | Built-in USB video | 🔵 Synthetic 720p H.264 stream passed on the chamber port. | 🟡 Awaiting user results |
| Nozzle camera | USB `32e6:9221` on hub port `1.2`, if fitted | Built-in USB video | 🔵 Synthetic USB camera detected on hub port `1.2`. | 🟢 [Confirmed by user (driver binding only) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/287) |
| CFS | `G30`, firmware 150 | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| CFS | `G32`, firmware 153 | Built-in UART | 🔵 Original firmware reported online and idle in Scribbler with main MCU `120_G32` and nozzle MCU `130_G30`. This startup test did not include printing or filament changes. | 🟡 Awaiting user results |
| CFS | `G31`, firmware 236, 238 | Built-in UART · Partial support | 🟠 Read simulated firmware versions. Drying requires a printer. | 🟡 Awaiting user results |
| CFS | `G51`, firmware 237, 238 | Built-in UART · Partial support | 🟠 Read simulated firmware versions. Drying requires a printer. | 🟡 Awaiting user results |
| Storage | eMMC with A/B firmware slots, reported `DV4032` | Built-in MMC | 🔵 Emulated read-only eMMC and UDISK passed. Physical partition layout and slot switching are outside that test. | 🟢 [Confirmed by user (slot recovery) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8124844941); 🟢 [UDISK read · since kernel 2.0.1](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8137134598) |
| USB probe | [Cartographer](../guides/08-cartographer.md) | Built-in CDC ACM | 🔵 Generic CDC ACM device detected on hub port `1.1`. | 🟡 Awaiting user results |

The TJC display and touch passed on a developer kernel 2.0.3 ([#232](https://github.com/carmanspb/k2-unlocked/issues/232#issuecomment-8161824801)). A separate report ([#287](https://github.com/carmanspb/k2-unlocked/issues/287)) remains inconclusive; the screen and touch did not pass on that printer. The successful result does not establish printing or full compatibility for every Pro.

## Check your printer
> [!TIP]
> If you only want to identify your hardware, [collect a read-only hardware report](../faq/09-hardware-report.md).

[Run the compatibility check](../get-k2-unlocked/01-kernel-compatibility.md) and tap each of the five targets as it appears. When you [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml), paste the generated hardware report if available and tell us which taps registered and whether you used Ethernet or Wi-Fi.
