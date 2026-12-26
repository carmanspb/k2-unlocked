# Base K2 hardware support

Kernel support for the base Creality K2 is in development. Installation of
K2 Unlocked is not supported on this model yet. The test results for the

## Hardware variants

I use Scribbler for software compatibility checks. [Check it out on GitHub](https://github.com/destinal/scribbler). Base K2 emulation is still pending.

**Test results** show what I verified. **User reports** show what owners reported for that variant. I update the table as I review [compatibility reports](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).

| Component | Hardware or firmware variant | Kernel support | Test results | User reports |
| --- | --- | --- | --- | --- |
| Mainboard | `CR0CN200400C10` | In development | F021 profiles found in stock firmware. | 🟡 Awaiting user results |
| Main MCU | `ttyS2` | In development | Stock configuration only. | 🟡 Awaiting user results |
| Nozzle MCU | `ttyS3` | In development | Stock configuration only. | 🟡 Awaiting user results |
| CFS | G30 150 and G32 153 | In development | Stock package only. | 🟡 Awaiting user results |
| Display and touch | Panel and touch controller | In development | Untested | 🟡 Awaiting user results |
| Wi-Fi and cameras | SDIO and USB devices | In development | Untested | 🟡 Awaiting user results |
| Kernel and installation | Base K2 (F021) | Unavailable | 🔴 No kernel trial or installation. | 🔴 No support yet |

Stock 1.1.8.9 includes a second board profile, `F021_CR0CN200400C10_1`. Bundled firmware versions can differ from the connected hardware.

## Share a read-only report

On any stock version, use the [read-only report instructions](../faq/09-hardware-report.md). The development tool leaves both boot slots untouched.

Please [submit a compatibility report on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml). Choose **Inventory only** and **Read-only hardware report**. I update this table as I review reports from base K2 owners.
