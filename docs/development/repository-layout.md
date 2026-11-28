# Repository layout and ownership

K2 Unlocked has 11 repositories with separate responsibilities. These are the agreed development boundaries, not a claim that every component already has a production package or release pipeline.

| Repository | Owns |
| --- | --- |
| [k2-unlocked](https://github.com/carmanspb/k2-unlocked) | Distribution assembly, component pins/checksums, compatibility manifests, approved OTA releases, installation, integration tests, and stock recovery orchestration |
| [k2-unlocked-platform](https://github.com/carmanspb/k2-unlocked-platform) | Kernel, device trees, root filesystem, toolchain, OS build, boot and base service integration |
| [k2-unlocked-config](https://github.com/carmanspb/k2-unlocked-config) | Printer/board profiles, shared macros, extruder/hotend/probe/accessory fragments, configuration schemas/defaults and component configuration migrations |
| [k2-unlocked-klipper](https://github.com/carmanspb/k2-unlocked-klipper) | Klipper host/controller integration and K2 motion, motors, CFS and probing support |
| [k2-unlocked-moonraker](https://github.com/carmanspb/k2-unlocked-moonraker) | Moonraker API/backend integration, service controls, and exposure of distribution-approved update operations |
| [k2-unlocked-fluidd](https://github.com/carmanspb/k2-unlocked-fluidd) | Fluidd presentation, interaction and frontend integration |
| [k2-unlocked-mainsail](https://github.com/carmanspb/k2-unlocked-mainsail) | Mainsail presentation, interaction and frontend integration |
| [k2-unlocked-touchscreen](https://github.com/carmanspb/k2-unlocked-touchscreen) | Native touchscreen application, interaction, assets and its component packaging |
| [k2-unlocked-camera](https://github.com/carmanspb/k2-unlocked-camera) | Camera discovery, capture, streaming, snapshots and camera lifecycle |
| [k2-unlocked-creality-bridge](https://github.com/carmanspb/k2-unlocked-creality-bridge) | Optional Creality account/app/cloud integration and adapters to the shared control/camera services |
| [k2-unlocked-cartographer](https://github.com/carmanspb/k2-unlocked-cartographer) | Cartographer integration code and calibration tooling; reusable configuration fragments belong in the config repository |

The platform produces the OS foundation. Components provide functionality and their packages. The distribution selects a tested combination and controls installation, compatibility, migration sequencing and rollback. Config owns reusable configuration content; the distribution decides which version/profile combination ships. Printer-specific overrides remain separate.

## Shared boundaries

- Run one printer-control backend and one macro/configuration source. Fluidd, Mainsail, the touchscreen and the optional bridge consume shared APIs rather than creating competing control owners.
- Give camera capture one owner. Interfaces and the bridge consume its streams/snapshots; a viewer defect can belong to an interface, while a failing shared producer belongs to camera.
- Keep factory identity preservation and stock recovery independent of whether Creality account support is enabled.
- Bring upstream changes into the relevant component, validate them, and release through K2 Unlocked's approved manifests. Installed printers must not automatically track upstream `main`, `master`, or `develop`.
- Preserve upstream history, licensing and attribution. The Klipper, Moonraker, Fluidd and Mainsail repositories began as private upstream imports, not GitHub-network forks.

## Current state and reporting

As verified on 2026-11-27, all repositories exist and use `main` as their default branch. The touchscreen is public; the other repositories are private. Public availability is the intended direction, but visibility changes are separate owner decisions. Check current access rather than inferring that a missing page means a project does not exist.

The existing OpenKlipper integration remains a transition/reference project, not an additional repository in this 11-project distribution split. Camera was created as a new repository; touchscreen and Cartographer were renamed from the earlier projects.

Route issues by evidence about the responsible layer, not just the screen where an error appeared. See [bug reports and transfers](bug-reports.md) and [CONTRIBUTING.md](../../CONTRIBUTING.md).
