# OTA package preparation

Read the [development guide](../docs/development/ota-package-preparation.md) for artifact contracts, protected storage, assembly and recovery rules.

`prepare_ota.py` validates locally supplied, checksum-pinned platform/component artifacts and creates an offline workspace. `protected-paths.json` defines forbidden filesystem destinations and reserved filenames. `manifest.example.json` illustrates the input format with nonfunctional placeholder hashes.

The command prepares inputs; image creation, installation and release publication are separate operations. No stock Creality root filesystem is used as a template.
