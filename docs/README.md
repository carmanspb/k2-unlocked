# Documentation

## Printer-owner guides

- [Owner guides](https://k2unlocked.org/guides/index.html) · [Guide index and Markdown sources](user-guide/README.md)
- [Install K2 Unlocked](https://k2unlocked.org/install.html) · [Installation Markdown](../site/content/get-k2-unlocked/02-install.md)
- [Switch between K2 Unlocked and Creality](https://k2unlocked.org/switch-firmware.html) · [Switch firmware Markdown](../site/content/guides/10-switch-firmware.md)
- [Performance comparison](https://k2unlocked.org/performance.html) · [Performance Markdown](../site/content/features/02-performance-comparisons/01-performance.md)

## Development policies

- [Contributing](../CONTRIBUTING.md): repository selection, bug reports, development and release boundaries.
- [Bugs, improvements, and discussions](development/bug-reports.md): where to post and what to include.
- [PR policy](development/pull-requests.md): task branches, validation, review, and owner-only merges.
- [Documentation privacy and portability](development/documentation-privacy.md): personal-data exclusion, portable paths, sanitized examples, and review requirements.

Keep measured behavior separate from source inspection and proposed K2 Unlocked behavior. References must state hardware/firmware scope, observation date, evidence, and remaining questions. Revalidate version-dependent claims before implementation.

All documentation and supporting artifacts must follow the privacy and portability policy.

## Target architecture

- [Software distribution](distribution%20and%20updates/distribution.md): package ownership, compatibility, signed repositories and firmware assembly.

## Release orchestration

- [Release orchestration guides](release-orchestration/README.md): perform
  a release, configure and test the pipeline, and maintain release automation.

## Development guides

- [Scribbler kernel and Klipper tests](development/scribbler-klipper.md) cover direct MCU execution, the ARM guest, and host controls.
- [Software updates](distribution%20and%20updates/updates.md) explains when K2 System offers packages or a firmware upgrade.
- [On-printer firmware upgrades](development/firmware-upgrades.md) covers staging, slot selection, trial boot, confirmation and recovery.
- [Full firmware upgrade flow](development/firmware-update-flow.md) traces touchscreen confirmation, hardware checks in RAM, slot changes and diagnostics.

- [Firmware assembly and installer package](../packaging/README.md): assemble the A/B firmware ZIP and verify its component inputs.
- [OTA package preparation](development/ota-package-preparation.md): pinned component artifacts, protected storage, firmware assembly and recovery boundaries.
- [Firmware assembly layout](development/firmware-assembly-layout.md): installed components, persistent storage, and runtime mounts.
- [Collect printer logs](development/collect-printer-logs.md) explains how to collect full or targeted diagnostic archives over SSH.
- [Folder permissions](development/folder-permissions.md): target owners, groups, and modes for image assembly and startup.
- [Platform Services overview](https://github.com/carmanspb/k2-unlocked-platform-services/blob/main/docs/services-overview.md): service selection, startup dependencies, and settings provisioning.
- [Repository layout and ownership](development/repository-layout.md): subproject ownership, shared boundaries, and approved OTA flow.
- [Repository protection setup](development/repository-protection.md): protection policy, version-controlled ruleset configuration and enforcement verification.

## Stock Creality firmware specifics

- [Stock Creality firmware overview](stock-creality/README.md): verified platform baseline, evidence, and open research.
- [Updates and recovery](stock-creality/updates-and-recovery.md): official packages, A/B slots, shared overlay, and restoration.
- [Identity and user data](stock-creality/identity-and-user-data.md): factory selectors, secure storage, calibration, and preservation.
- [Protected storage and rollback files](stock-creality/preservation-map.md): physical identity locations, persistent files, backup gaps, and restore requirements.
- [Creality account and services](stock-creality/account-and-services.md): optional app/cloud integration and service boundaries.
- [Camera](stock-creality/camera.md): capture ownership, local/cloud transport, and restart behavior.
