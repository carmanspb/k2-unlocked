# Documentation

## Development policies

- [Contributing](../CONTRIBUTING.md): repository selection, bug reports, development and release boundaries.
- [Bug reports and issue routing](development/bug-reports.md): report contents, component ownership and issue transfers.
- [PR policy](development/pull-requests.md): task branches, validation, review, and owner-only merges.
- [Documentation privacy and portability](development/documentation-privacy.md): personal-data exclusion, portable paths, sanitized examples, and review requirements.

Keep measured behavior separate from source inspection and proposed K2 Unlocked behavior. References must state hardware/firmware scope, observation date, evidence, and remaining questions. Revalidate version-dependent claims before implementation.

Document responsibilities, procedures and technical reference facts. Keep task reports, rollout snapshots and repository visibility inventories in issues, PRs or release records. All documentation and supporting artifacts must follow the privacy and portability policy.

## Development guides

- [OTA package preparation](development/ota-package-preparation.md): pinned component artifacts, protected storage, firmware assembly and recovery boundaries.

- [Repository layout and ownership](development/repository-layout.md): the 11 subprojects, shared boundaries and approved OTA flow.
- [Repository protection setup](development/repository-protection.md): protection policy, version-controlled ruleset configuration and enforcement verification.

## Stock Creality firmware specifics

- [Stock Creality firmware overview](stock-creality/README.md): verified platform baseline, evidence, and open research.
- [Updates and recovery](stock-creality/updates-and-recovery.md): official packages, A/B slots, shared overlay, and restoration.
- [Identity and user data](stock-creality/identity-and-user-data.md): factory selectors, secure storage, calibration, and preservation.
- [Protected storage and rollback files](stock-creality/preservation-map.md): physical identity locations, persistent files, backup gaps, and restore requirements.
- [Creality account and services](stock-creality/account-and-services.md): optional app/cloud integration and service boundaries.
- [Camera](stock-creality/camera.md): capture ownership, local/cloud transport, and restart behavior.
