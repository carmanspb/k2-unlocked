# Development

>  Note about AI usage
> *K2 unlocked code was mostly written and maintained by my own AI software development factory.*
> *No, It was not "vibecoded". In my carear I have wear a lot of hats. I help teams improve how they work, lead technical programs, and manage products.I've built a few products of my own, too.*
> *I closely work with software team, and I am not far from my roots as a Senior Software Developer*
> *And my AI software factory follows a lot of things I set up in my teams*

## AI Software DEvelopment Factory
It is a separate project by itself.
I used K2 Unlocked to level up the implementation I already had.

A custom AI software factory coordinates multiple local and mainstream AI models between different stages of implementation. Foe example: code creation, testing, documentation,code review, end-to-end testing, deployment, etc.
It has mix of mandatory deterministic and prompt gates to do the delivery.All subagents have a separation of concerns and can not change work of other stream on a level of worktrees access.
All development is based on standardized document that combines specs, architecture and user story parts.

Specs creation is usually done when I have a free time to speak with agent: while i am driving or doing chores.
Through discussion I identify the need, architecture and implementation details and let the agent to fill the rest and update Jira.
After I am happy with spec content it moves into ready for development with priority

Orchestration agent is mostly feeds the pipeline of ready for development specs and coordinates dispatch of models based on their role and complexity of task.
It also responsible for work brakedown and parallelization when appropriate.

After I review and merge code I define deployment time so orchestrator can coordinate build, deployment and end-to-end testing.

## System architecture

K2 unlocked is a mix of K2Unlocked implementation and open source apps.
Thus strict following principles of separation of concerns across repositories, Architectural decisions and APIs.

The platform provides the operating system and installer. Each component repository maintains its own source code and packaging.
The distribution repository defines which versions ship together, how existing installations migrate and which hardware configurations a release supports.
The touchscreen, Fluidd and Mainsail share a single printer control system.
All three use the Moonraker API to communicate with Klipper. 
Printer profiles and macros define hardware-specific behavior in one place, so changes to a probing routine or filament change sequence apply across all three interfaces.

## Automated builds, dependencies identification and distribution

!To rewrite....

The distribution records the selected component versions and checksums for each firmware build. Changes to the release selection, package feed configuration or packaging on `develop` trigger the [firmware build workflow](https://github.com/carmanspb/k2-unlocked/blob/develop/.github/workflows/assemble-candidate.yml).

GitHub Actions calculates the firmware version from the distribution and component changes, generates release notes, verifies the selected build artifacts and tests package installation. It then assembles and validates the firmware candidate. Release approval is a separate step.

K2 Unlocked supports two update paths.

- **Full firmware releases** include the kernel and operating system. The [dual-slot installer](../get-k2-unlocked/02-install.md) writes to the inactive slot and supports a one-time trial boot.
- **Individual package updates** deliver applications and services through a [signed package feed](../features/13-package-feed/overview.md). The installed platform and release channel determine which updates are available.

## Source repositories

| Repository | Responsibility |
| --- | --- |
| [K2 Unlocked distribution](https://github.com/carmanspb/k2-unlocked) | Component selection, integration tests, firmware assembly and recovery |
| [Platform](https://github.com/carmanspb/k2-unlocked-platform) | Linux kernel, device trees, Alpine Linux root filesystem, toolchain and dual-slot installer |
| [Platform Services](https://github.com/carmanspb/k2-unlocked-platform-services) | System services, startup order and dependencies |
| [Package Feed](https://github.com/carmanspb/k2-unlocked-package-feed) | Signed packages and update channels |
| [Printer Configuration](https://github.com/carmanspb/k2-unlocked-config) | Printer and board profiles, hardware options, shared macros and configuration migrations |
| [Klipper](https://github.com/carmanspb/k2-unlocked-klipper) | Motion control, probing, calibration and CFS operation |
| [Moonraker](https://github.com/carmanspb/k2-unlocked-moonraker) | Printer API Brocker |
| [Fluidd](https://github.com/carmanspb/k2-unlocked-fluidd) | Fluidd web interface and K2 integrations |
| [Mainsail](https://github.com/carmanspb/k2-unlocked-mainsail) | Mainsail web interface and K2 integrations |
| [Native Touchscreen](https://github.com/carmanspb/k2-unlocked-touchscreen) | Native application for the printer display |
| [Camera](https://github.com/carmanspb/k2-unlocked-camera) | Camera discovery, video capture, streaming and snapshots |
| [Print Watch](https://github.com/carmanspb/k2-unlocked-print-watch) | Models for on-device detection of bed debris and failed prints |
| [Creality Bridge](https://github.com/carmanspb/k2-unlocked-creality-bridge) | Integration with Creality Print and Creality Cloud services |

## Contributing

- [Contribution guidelines](https://github.com/carmanspb/k2-unlocked/blob/main/CONTRIBUTING.md)
- [Repository layout and ownership](https://github.com/carmanspb/k2-unlocked/blob/main/docs/development/repository-layout.md)
- [Bug reports](https://github.com/carmanspb/k2-unlocked/blob/main/docs/development/bug-reports.md)
- [Hardware testing and other ways to contribute](Want-to-help.md)
