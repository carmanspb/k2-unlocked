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

**Test results** show what I verified. **User reports** include my reference K2 Plus. A green confirmation applies to the specific hardware function tested, not the entire printer. I update the table as I review [compatibility reports](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

Kernel versions indicate the earliest confirmed test of the stated function, not the minimum supported version or a guarantee for other hardware combinations. These are K2 Unlocked kernel versions, not Creality firmware or distribution release numbers. The print reports for distribution 5.6.0 use [kernel 2.0.0](https://github.com/carmanspb/k2-unlocked-platform/actions/runs/52072431060/job/161010902079). The motor and MCU variants are listed in the [same printer’s hardware report](https://github.com/carmanspb/k2-unlocked/issues/281).

🟢 **Physical printer** · 🔵 **Emulation** · 🟠 **Partial support** · 🔴 **Unavailable or disabled**

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| LCD | `gc9503cv_ue_480_800` | Built-in, RGB with SPI | 🟢 Verified on the reference K2 Plus. 🔵 [Modeled display and 5/5 touch targets passed](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/confirmed/f008-c13-gc9503-evidence.md). | 🟢 [Confirmed by user (visible display) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/281) |
| LCD | `st7701_9bit_spi_tjc_480_800` | Built-in, RGB with SPI | 🔵 [Stock-derived display initialization and modeled targets passed on a development kernel](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/provisional/f008-st7701-evidence.md). | 🟡 Awaiting user results |
| LCD | `st7701_9bit_spi_tjc_lc_480_800` | Built-in, RGB with SPI | 🔵 [Stock-derived display initialization and modeled targets passed on a development kernel](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/provisional/f008-st7701-evidence.md). | 🟡 Awaiting user results |
| LCD | `st7701_9bit_spi_tjc_lc6_480_800` | Built-in, RGB with SPI | 🔵 [Stock-derived display initialization and modeled targets passed on a development kernel](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/provisional/f008-st7701-evidence.md). | 🟡 Awaiting user results |
| LCD | `st7701_9bit_spi_dc_480_800` | Built-in, RGB with SPI | 🔵 [Stock-derived display initialization and modeled targets passed on a development kernel](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/provisional/f008-st7701-evidence.md). | 🟢 [Confirmed by user (visible display) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/231#issuecomment-8119331833) |
| Touchscreen | Goodix GT9xx at `0x14` | Built-in, Goodix GT911 | 🟢 GT911 detected and registered for input. | 🟢 [Confirmed by user (5/5 touch targets) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/231#issuecomment-8119331833) |
| Mainboard | `CR0CN240319C13`, structure 0 | K2 Plus device tree | 🟢 Boot and print tests passed. | 🟢 [Confirmed by user (kernel boot) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/281) |
| Mainboard | `CR0CN240110C10`, structure 0 | K2 Plus device tree | 🔵 Shared Plus device tree booted. Board revision unconfirmed. | 🟡 Awaiting user results |
| Mainboard | `CR0CN240319C14`, structure 0 | K2 Plus device tree | 🔵 Shared Plus device tree booted. Board revision unconfirmed. | 🟡 Awaiting user results |
| Main MCU | `140_G32`, firmware `022` | Built-in UART | 🟢 Klipper connected on `ttyS2`. 🔵 With the `130_G30` nozzle MCU, Klipper homed with and without a simulated CFS. The external-spool print passed pause, resume and cancellation checks. | 🟢 [Confirmed by user (print) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/284) |
| Nozzle MCU | `130_G30`, firmware `021` | Built-in UART | 🟢 Klipper connected on `ttyS3`. 🔵 The original nozzle firmware ran during heating and contact probing. Mesh accuracy remains unverified. | 🟢 [Confirmed by user (print) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/284) |
| Closed-loop motors | `021_C30`, `022_C30`, `023_C30` with firmware `002.081` | Built-in UART | 🟢 Motion verified during prints. Exact motor revisions unconfirmed. | 🟢 [Confirmed by user (022/023, print) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/284) |
| Belt controller | `023_C03`, firmware `001` | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| RFID reader | `010_G21`, firmware `009` or `010` | Built-in UART | 🔵 Read simulated firmware versions over RS-485. | 🟡 Awaiting user results |
| Wi-Fi | AP6256 / BCM43456 | Module, `brcmfmac` | 🟢 Connected over Wi-Fi. 🔵 [Real kernel driver registered, joined an emulated network and exchanged data](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/confirmed/f008-ap6256-evidence.md). | 🟢 Confirmed by user · kernel version not reported |
| Wi-Fi | AP6212A / BCM43438 | Module, `brcmfmac` | 🔵 [Real kernel driver registered, joined an emulated network and exchanged data](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/provisional/f008-ap6212a-evidence.md). Physical radio unverified. | 🟡 Awaiting user results |
| Ethernet | RMII | Built-in, `dwmac-sun8i` | 🟢 100 Mbps link established. | 🟢 Confirmed by user · kernel version not reported |
| Chamber camera | `STD-9613V2`, USB `1d6c:0103` | Built-in USB video | 🟢 Detected and streamed video. 🔵 [Modeled H.264 capture and CDC serial traffic passed together](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/confirmed/c13-chamber-usb-evidence.md). | 🟢 [Confirmed by user (camera capture) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/231#issuecomment-8132220042) |
| Nozzle camera | XWF-1080p6, USB `32e6:9221` on hub port `1.2` | Built-in USB video | 🟢 USB video driver loaded. Streaming disabled. | 🟢 [Confirmed by user (driver binding only) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/231#issuecomment-8119331833) |
| CFS | `G30`, firmware 142 | Built-in UART | 🔵 Read simulated firmware IDs over RS-485. | 🟡 Awaiting user results |
| CFS | `G30`, firmware 150 | Built-in UART | 🔵 Original firmware switched from slot A to B during a virtual print. | 🟡 Awaiting user results |
| CFS | `G32`, firmware 142 and 152 | Built-in UART | 🔵 Read simulated firmware IDs over RS-485. | 🟡 Awaiting user results |
| CFS | `G32`, firmware 153 | Built-in UART | 🔵 Original firmware switched from slot A to B during a virtual print. | 🟢 [Confirmed by user (printing) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/292) |
| CFS | `G31`, firmware 221, 222, 236, 239 | Built-in UART · Partial support | 🟠 Read simulated firmware versions. Drying requires a printer. | 🟡 Awaiting user results |
| CFS | `G51`, firmware 237, 239 | Built-in UART · Partial support | 🟠 Read simulated firmware versions. Drying requires a printer. | 🟡 Awaiting user results |
| Storage | eMMC with A/B firmware slots, reference `DV4032` | Built-in MMC | 🟢 Boot and return to stock verified. 🔵 [Read-only eMMC/UDISK and exact reference partition layout checked](https://github.com/carmanspb/scribbler/blob/a85e07c2cd1d36f0c636b9c74d75f0695cb21763/qemu/hw/arm/fixtures/confirmed/f008-dv4032-storage-evidence.md). | 🟢 [Confirmed by user (kernel trial and recovery) · since kernel 2.0.0](https://github.com/carmanspb/k2-unlocked/issues/231#issuecomment-8119331833) |
| USB probe | [Cartographer](../guides/08-cartographer.md) | Built-in CDC ACM | 🟢 Klipper connected to the probe. | 🟢 Confirmed by user · kernel version not reported |


The SPI DC display has passed on several printers ([#231](https://github.com/carmanspb/k2-unlocked/issues/231)), but other C13 owners reported no visible targets or registered taps on kernel 2.0.0 ([#289](https://github.com/carmanspb/k2-unlocked/issues/289), [#313](https://github.com/carmanspb/k2-unlocked/issues/313)). Those trials confirmed boot, chamber capture and recovery only. Green entries record successful results; they do not mean every printer with the same panel selector works.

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
