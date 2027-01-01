# Repository layout and ownership

K2 Unlocked separates distribution and component responsibilities across these repositories.

| Repository | Owns |
| --- | --- |
| [k2-unlocked](https://github.com/carmanspb/k2-unlocked) | Distribution assembly, component pins/checksums, compatibility manifests, approved releases, firmware ZIP assembly, integration tests, and stock recovery orchestration |
| [k2-unlocked-platform](https://github.com/carmanspb/k2-unlocked-platform) | Kernel, device trees, root filesystem, toolchain, OS build, boot integration, shared A/B installer, and slot packer |
| [k2-unlocked-platform-services](https://github.com/carmanspb/k2-unlocked-platform-services/blob/main/docs/services-overview.md) | Platform service definitions, implementations, startup dependencies, and build selection contract |
| [k2-unlocked-config](https://github.com/carmanspb/k2-unlocked-config) | Printer/board profiles, shared macros, extruder/hotend/probe/accessory fragments, configuration schemas/defaults and component configuration migrations |
| [k2-unlocked-klipper](https://github.com/carmanspb/k2-unlocked-klipper) | Klipper host/controller integration, K2 motion, motors, CFS, probing, and Cartographer integration and calibration tooling |
| [k2-unlocked-hardware-bus](https://github.com/carmanspb/k2-unlocked-hardware-bus) | Native RS-485 transport ownership, device adapters, command scheduling, bounded recovery, and transport diagnostics |
| [k2-unlocked-moonraker](https://github.com/carmanspb/k2-unlocked-moonraker) | Moonraker API/backend integration, service controls, and exposure of distribution-approved update operations |
| [k2-unlocked-fluidd](https://github.com/carmanspb/k2-unlocked-fluidd) | Fluidd presentation, interaction and frontend integration |
| [k2-unlocked-mainsail](https://github.com/carmanspb/k2-unlocked-mainsail) | Mainsail presentation, interaction and frontend integration |
| [k2-unlocked-touchscreen](https://github.com/carmanspb/k2-unlocked-touchscreen) | Native touchscreen application, interaction, assets and its component packaging |
| [k2-unlocked-camera](https://github.com/carmanspb/k2-unlocked-camera) | Camera discovery, capture, streaming, snapshots and camera lifecycle |
| [k2-unlocked-creality-bridge](https://github.com/carmanspb/k2-unlocked-creality-bridge) | Optional Creality account/app/cloud integration and adapters to the shared control/camera services |

The platform produces the OS foundation. Components provide functionality and their packages. The distribution selects a tested combination and packages the shared Platform installer with it. The distribution controls compatibility, migration sequencing and release policy. Config owns reusable configuration content; the distribution decides which version/profile combination ships. Printer-specific overrides remain separate.

For the target APK packaging and configuration ownership boundaries, see
[software distribution](../distribution%20and%20updates/distribution.md#package-ownership).

## Shared boundaries

- Run one printer-control backend and one macro/configuration source. Fluidd, Mainsail, the touchscreen and the optional bridge consume shared APIs rather than creating competing control owners.
- Give the vendor RS-485 bus one owner. Hardware Bus serializes motor, CFS, and reader requests; Klipper owns print and motion safety through its client. The standard Klipper MCU transport remains separate.
- Give camera capture one owner. Interfaces and the bridge consume its streams/snapshots; a viewer defect can belong to an interface, while a failing shared producer belongs to camera.
- Keep factory identity preservation and stock recovery independent of whether Creality account support is enabled.
- Bring upstream changes into the relevant component, validate them, and release through K2 Unlocked's approved manifests. Installed printers must not automatically track upstream `main`, `master`, or `develop`.
- Preserve upstream history, licensing and attribution when importing component changes.

Report K2 Unlocked issues in the [main repository](bug-reports.md). Use the ownership map to decide where the implementation changes belong.
