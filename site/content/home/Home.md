# ![K2 Unlocked. Fully open, tuned for efficiency, community driven.](../../../assets/banner.png)




**K2 Unlocked is alternative firmware that gets more out of your Creality K2.**

It runs on a [K2-tuned Linux 6.18.66 kernel](../features/02-platform/02-platform-kernel.md)  and a lean [Alpine Linux 3.25.0 base](../features/02-platform/01-platform-overview.md), with Klipper and Moonraker under the hood. Control your printer through Fluidd, Mainsail, or a [feature-rich, responsive touchscreen](../features/01-touchscreen/overview.md). Map multicolor jobs to your loaded spools with full [CFS integration](../features/00-multicolor/overview.md), or use a [Cartographer 3D probe](../features/01-touchscreen/25-touchscreen-cartographer-integration.md), [FlowTech hotend](../features/01-touchscreen/27-touchscreen-flowtech-hotend-integration.md), or [DXC2 extruder](../features/01-touchscreen/26-touchscreen-dxc2-extruder-integration.md) with built-in support.

[Print Watch](../features/08-print-watch/overview.md) uses models tuned for K2 camera views to check frequently for bed debris and failed prints, right on the printer. K2 Unlocked can also flag when filament is loaded but isn’t feeding as expected. [Creality Bridge](../features/10-creality-bridge/overview.md) keeps Creality Print and optional Creality Cloud available, and you can [update individual apps and services](../features/13-package-feed/overview.md) without reinstalling the firmware.

## Why I built K2 Unlocked

> *I was excited when I got my K2 Plus. The more I used it, the more it bugged me that Creality had paired such good hardware with software that was slow, unreliable, and...closed.*
>
> *I wanted faster, more consistent prints without having to babysit the printer.*
> *I wanted to run modern Klipper (an open one, please!) with Cartographer 3D and proper print routines.*
> *I wanted at least Obico-level failed print detection to run right on the printer.*
> *I wanted... I wanted it all...*
>
> *Eventually,after another one failed 16 hour print, I got fed up enough to build K2 Unlocked myself.*

## Yes, it is packed with features
[Here](/features/index.html)is just a glimps of them.
It is [fast](../performance/performance-comparison.md) too.

## Getting Started

Start with [printer compatibility](../features/02-platform/03-platform-compatibility.md), then follow the [installation guide](../guides/install.md). 

Already installed? [Set up and calibrate](../guides/01-setup.md), [start a print](../guides/03-printing.md), or [check for updates](../guides/08-updates.md). See [all owner guides](../guides/overview.md).

See the [K2 Plus performance comparison](../performance/performance-comparison.md) for the measured results and test conditions.

## Development

Explore the distribution architecture in the main repository. Open a component’s GitHub repository for its source, documentation, and contribution guidelines.
- [K2 Unlocked distribution](https://github.com/carmanspb/k2-unlocked)
- [Platform](https://github.com/carmanspb/k2-unlocked-platform)
- [Platform Services](https://github.com/carmanspb/k2-unlocked-platform-services)
- [Package Feed](https://github.com/carmanspb/k2-unlocked-package-feed)
- [Printer Configuration](https://github.com/carmanspb/k2-unlocked-config)
- [Klipper](https://github.com/carmanspb/k2-unlocked-klipper)
- [Moonraker](https://github.com/carmanspb/k2-unlocked-moonraker)
- [Fluidd](https://github.com/carmanspb/k2-unlocked-fluidd)
- [Mainsail](https://github.com/carmanspb/k2-unlocked-mainsail)
- [Native Touchscreen](https://github.com/carmanspb/k2-unlocked-touchscreen)
- [Camera](https://github.com/carmanspb/k2-unlocked-camera)
- [Print Watch](https://github.com/carmanspb/k2-unlocked-print-watch)
- [Creality Bridge](https://github.com/carmanspb/k2-unlocked-creality-bridge)

## Guides

Setting up your printer or starting a job? Follow the screens from [first setup to first print](../guides/02-first-print.md), [map a multicolor job](../guides/04-multicolor.md), or [browse all guides](../guides/overview.md).

## Supporting K2 Unlocked

Testing, documentation, and bug reports help improve the project.

[How to contribute](https://github.com/carmanspb/k2-unlocked/blob/main/CONTRIBUTING.md)

## Need help?

Find out where to ask a question or report a problem.

[Get help](https://github.com/carmanspb/k2-unlocked/blob/main/docs/development/bug-reports.md)

## Affiliation

K2 Unlocked is an independent open-source project for Creality K2 printers. Creality has no affiliation with K2 Unlocked and does not endorse it. K2 Unlocked does not bundle proprietary Creality code, scripts, or binaries.
