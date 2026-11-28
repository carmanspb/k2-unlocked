# Reporting bugs

Use the [repository ownership map](repository-layout.md) before opening a report. Search that repository's open and closed issues first. If a matching report exists, add your reproduction details there instead of opening a duplicate.

## Choose a repository

| Evidence | Route |
| --- | --- |
| Fluidd-only presentation or interaction failure | `k2-unlocked-fluidd` |
| Mainsail-only failure | `k2-unlocked-mainsail` |
| Native-screen interaction/rendering failure | `k2-unlocked-touchscreen` |
| Shared Moonraker API/service-control failure | `k2-unlocked-moonraker` |
| Motion, motor, CFS or core probing implementation failure | `k2-unlocked-klipper` |
| Shared profile, macro or configuration-fragment defect | `k2-unlocked-config` |
| Shared camera capture/stream/snapshot failure | `k2-unlocked-camera` |
| Creality account/app adapter failure | `k2-unlocked-creality-bridge` |
| Cartographer integration/calibration code defect | `k2-unlocked-cartographer` |
| Kernel, USB/driver, root filesystem or base-OS defect | `k2-unlocked-platform` |
| Release assembly, pins, compatibility, installer, OTA, coordinated migration or recovery defect | `k2-unlocked` |

A frontend displaying a backend error is not proof of a frontend bug. Compare the relevant API response or another client where practical. If ownership remains unclear or the tracker is inaccessible, use a distribution triage issue, state the uncertainty, and record the evidence. Report K2 Unlocked defects in the corresponding K2 Unlocked repository.

For a defect spanning components, select a canonical root-cause owner and link independently actionable component tasks. Use a distribution tracking issue only when release/integration work is needed; do not mirror every component bug here.

## Create a useful report

Use a specific title describing the failure and trigger, such as `Fluidd: camera view froze after reconnect`. Describe the observed failure rather than a proposed fix.

Include the owning component, affected release/component versions, relevant non-unique printer model/board/options, reproduction steps, expected and actual behavior, frequency, and a small sanitized evidence sample. State whether results came from code inspection, simulator/automated checks or a live printer. Explain safety/print impact when relevant. If you cannot reproduce it reliably, describe what you observed and what remains uncertain.

Apply the [privacy policy](documentation-privacy.md). Exclude account/device values, host addresses, local PC paths, secrets, pairing/QR codes and raw backups. Use safe placeholders and field names. Screenshots need the same review as text. Include a small relevant excerpt rather than a full configuration or log.
