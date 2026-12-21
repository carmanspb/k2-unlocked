# Model profiles and local overrides

The firmware selects the profile for the K2 Plus or K2 Pro. The profiles supply model-specific motion, temperature, probing, and hardware limits. Shared macros use those limits when preparing a job, servicing filament, or parking the head.

Keep printer-specific settings in the installed local override file when the profile includes it. Copy your configuration before changing it. Config package updates preserve supported local overrides and existing Cartographer settings. A full firmware upgrade starts with fresh settings, so review the backup against the version you install.

[How the profiles are used at print start](../03-klipper/03-klipper-print-start.md) · [What happens at finish or cancel](../03-klipper/04-klipper-finish-cancel.md)
