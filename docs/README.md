# Documentation

## Printer-owner guides

- [Install K2 Unlocked](user-guide/install.md): compatibility check, stable firmware download, one-time trial, and default selection.
- [Switch between K2 Unlocked and Creality](user-guide/switch-firmware.md): choose the firmware to start on the next boot.

## Development policies

- [Contributing](../CONTRIBUTING.md): repository selection, bug reports, development and release boundaries.
- [Bugs, improvements, and discussions](development/bug-reports.md): where to post and what to include.
- [PR policy](development/pull-requests.md): task branches, validation, review, and owner-only merges.
- [Release notes](development/release-notes.md): user-facing categories, GitHub generation, and release review.
- [Documentation privacy and portability](development/documentation-privacy.md): personal-data exclusion, portable paths, sanitized examples, and review requirements.

Keep measured behavior separate from source inspection and proposed K2 Unlocked behavior. References must state hardware/firmware scope, observation date, evidence, and remaining questions. Revalidate version-dependent claims before implementation.

All documentation and supporting artifacts must follow the privacy and portability policy.

## Target architecture

- [Software distribution](distribution%20and%20updates/distribution.md): package ownership, compatibility, signed repositories and firmware assembly.
- [Software updates](distribution%20and%20updates/updates.md): component updates, major firmware upgrades and recovery.

## Development guides

- [Release K2 Unlocked](development/release-orchestration.md): everyday full and partial releases, approvals, deployment, and recovery.
- [Set up the release pipeline](development/release-setup.md): one-time administrator configuration of repositories, credentials, version baselines, signing, and Pages.
- [Release workflow inputs and controls](development/release-workflow-options.md): every release-related dispatch and reusable workflow option.
- [Validate coordinated releases](development/release-test-run.md): controlled test preparation and owner execution checklist.
- [Coordinated release finalization](development/release-finalization.md): stable approval, prepared publication, and exact retries.
- [Package releases](development/package-releases.md): target component packaging, release approval and publication process.
- [Firmware assembly and installer package](../packaging/README.md): assemble the A/B firmware ZIP and verify its component inputs.
- [OTA package preparation](development/ota-package-preparation.md): pinned component artifacts, protected storage, firmware assembly and recovery boundaries.
- [Firmware assembly layout](development/firmware-assembly-layout.md): installed components, persistent storage, and runtime mounts.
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
