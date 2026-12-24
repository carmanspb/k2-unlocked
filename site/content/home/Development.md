# Development

> **An important note about AI usage**
>
> *I use my own AI software development factory to write and maintain most of the K2 Unlocked code.*
> 
> *No, it was not "vibe-coded"*
>
> *I’ve worn a lot of hats throughout my career. I help teams improve how they work, lead technical programs, and manage products. I’ve built a few products of my own, too.*
> *I still work closely with software development teams, and I’m never too far from my roots as a senior software developer.*
>
> *When I built my AI software factory, I applied many of the same engineering and delivery practices I’ve introduced to the teams I work with.*

## AI software development factory

The factory is a separate project of mine. I was already using parts of it in my daily work when I started K2 Unlocked.
K2 Unlocked became a stress test for it and drove improvements along the way.

I use a mix of local and mainstream AI models for coding, testing, documentation, code review, deployment, and end-to-end testing, among other tasks:

 - Each agent has a predefined role that guides its behavior.
 - Each stage is gated by both deterministic checks and prompt-based reviews. 
 - Each agent has a specific responsibility with restricted access at the Git worktree level so agents working in parallel can’t change each other’s work.
 - Separating the intended behavior of each feature from its current implementation, together with mandatory test coverage, helps reduce functionality drift.

Of course, it has a lot of MCPs, context tools, token-friendly code search tools, and token usage optimizations.

All development starts with a standard document that brings the user story, technical requirements, and architecture together.
I usually start a spec whenever I have time to talk it through with an agent, often while I’m driving or doing chores. 
I work through the need, the architecture, and the implementation details, then let the agent fill in the rest and update Jira. 

I want to make it clear: I own architectural and integration decisions, priorities, acceptance criteria, and release decisions. 
Agents operate within those boundaries. Project-specific agent guidelines supplement the workflow without changing it.

Once I’m happy with the spec, I set its priority and move it to **Ready for Development**.
The orchestration agent picks up specs from that queue, breaks the work down into tasks, and uses a ruleset to decide which workflow to follow and which tasks can run in parallel.
It selects the model and capability tier for each task based on its role and complexity.

After I review and merge the code, I decide when to deploy. The orchestration agent then coordinates the build, deployment, and end-to-end testing.

And of course, I "eat my own dog food": K2 Unlocked is the only firmware I use for my K2 prints.

## System architecture

K2 Unlocked combines software developed specifically for the K2 with customizations and performance improvements to existing open-source projects. Each repository owns a distinct part of the system, with well-defined responsibilities and shared interfaces.

The touchscreen, Fluidd and Mainsail all communicate with Klipper through the Moonraker API. Hardware-specific behavior, including probing, calibration and filament changes, is defined in shared printer profiles and macros rather than implemented separately in each interface. Services such as Camera, Print Watch and Creality Bridge have their own responsibilities and can be maintained independently. System-level operations are owned by dedicated services.

The Platform owns the operating system, role separation, security, hardware support and installation, including the dual-slot boot and recovery mechanisms. The distribution defines which component versions ship together, which hardware configurations are supported, and how existing installations migrate.

One of the main challenges is the printer's limited CPU and memory. The same hardware has to handle motion control, the message broker, the touchscreen, camera streaming and image processing, on-device AI inference and other services. The Linux kernel, operating system and individual services are tuned specifically for the K2 SoC. The Print Watch models were trained for K2 camera views, and their weights and inference pipeline were optimized to reduce CPU and memory usage without compromising detection accuracy.

> *I may have gone a little overboard with the optimizations. See the [K2 Plus performance comparison with stock firmware](../features/02-performance-comparisons/01-performance.md)*

## Automated builds, dependency resolution and distribution

### Component builds and versioning

Each repository has its own build workflow and release cycle. The workflow assigns versions automatically based on changes in that project.
A new touchscreen build, for example, can ship while Klipper, Moonraker and the operating system stay at their current versions.
That build can then be automatically installed on real hardware and tested end to end.

### Package feeds

The [Package Feed](https://github.com/carmanspb/k2-unlocked-package-feed) determines which other packages and versions each component needs. It combines the requirements declared by each project with the packages available on the target Alpine Linux base. A change in one component can affect the dependencies of another, even when its source code hasn’t changed.

The feed workflow automatically builds Alpine packages (APKs) from the selected components, tests installation and signs the resulting package repository. K2 Unlocked maintains three separate feeds, **Stable**, **Beta** and **Alpha**. The printer’s release channel and installed platform determine which [package updates](../features/14-package-feed/overview.md) it can install.

Applications and services can ship through the package feeds independently. Kernel and platform upgrades require a full firmware release. 

### Firmware assembly and release verification

The [K2 Unlocked distribution](https://github.com/carmanspb/k2-unlocked) coordinates the release across projects. Its [automated build workflow](https://github.com/carmanspb/k2-unlocked/blob/develop/.github/workflows/assemble-candidate.yml) calculates the firmware version and generates release notes from changes across the distribution and its components.

The workflow verifies the selected builds against their recorded checksums and tests package installation. For full firmware releases, it combines the full package set with the kernel, operating system and installer, then runs integration checks on the assembled firmware.

A successful build is not the end of the release process. I deploy the release candidate to my K2 Plus for end-to-end testing on real hardware. This includes verifying the update or installation process and testing the affected printer functionality.

If something fails, the fix goes back into the relevant component, and a new release candidate is built and tested.

Once all required tests pass, the develop branches are merged into their stable branches and a new stable release is triggered, followed by another round of automated tests.

## Source repositories

| Repository | Responsibility |
| --- | --- |
| [K2 Unlocked distribution](https://github.com/carmanspb/k2-unlocked) | Component selection, integration tests, firmware assembly and recovery |
| [Platform](https://github.com/carmanspb/k2-unlocked-platform) | Linux kernel, device trees, Alpine Linux root filesystem, toolchain and dual-slot installer |
| [Platform Services](https://github.com/carmanspb/k2-unlocked-platform-services) | System services, startup order and dependencies |
| [Package Feed](https://github.com/carmanspb/k2-unlocked-package-feed) | Dependency resolution, APK packaging and signed update feeds |
| [Printer Configuration](https://github.com/carmanspb/k2-unlocked-config) | Printer and board profiles, hardware options, shared macros and configuration migrations |
| [Klipper](https://github.com/carmanspb/k2-unlocked-klipper) | Motion control, probing, calibration and CFS operation |
| [Moonraker](https://github.com/carmanspb/k2-unlocked-moonraker) | Printer API broker |
| [Fluidd](https://github.com/carmanspb/k2-unlocked-fluidd) | Fluidd web interface and K2 integrations |
| [Mainsail](https://github.com/carmanspb/k2-unlocked-mainsail) | Mainsail web interface and K2 integrations |
| [Native Touchscreen](https://github.com/carmanspb/k2-unlocked-touchscreen) | Native application for the printer display |
| [Camera](https://github.com/carmanspb/k2-unlocked-camera) | Camera discovery, video capture, streaming and snapshots |
| [Print Watch](https://github.com/carmanspb/k2-unlocked-print-watch) | Models for on-device detection of bed debris and failed prints |
| [Creality Bridge](https://github.com/carmanspb/k2-unlocked-creality-bridge) | Integration with Creality Print and Creality Cloud services |

## Contributing
  You don't need to use my AI software development factory to contribute to K2 Unlocked. Pick the repository that owns the functionality you're interested in and follow its contribution guidelines.
  
- [Contribution guidelines](https://github.com/carmanspb/k2-unlocked/blob/main/CONTRIBUTING.md)
- [Repository layout and ownership](https://github.com/carmanspb/k2-unlocked/blob/main/docs/development/repository-layout.md)
- [Bug reports](https://github.com/carmanspb/k2-unlocked/blob/main/docs/development/bug-reports.md)
- [Hardware testing and other ways to contribute](Want-to-help.md)
