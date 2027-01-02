# Software distribution

**Status: Target architecture.** This specification defines the intended
distribution contract, not the capabilities of an installed release.

K2 Unlocked uses Alpine Package Keeper (APK) to install and update
distribution-owned software. Component repositories build ordinary release payloads. Package Feed builds and signs APKs;
the distribution approves compatible snapshots and publishes them.

```mermaid
flowchart LR
    A[Component releases] --> B[Distribution validation]
    C[Platform release] --> B
    B --> D[Approved manifest]
    D --> E[Signed APK repository]
    D --> F[Complete firmware image]
    E --> G[Component updates]
    F --> H[Installation or major upgrade]
```

## Package ownership

Each package owns its installed files, defaults, dependencies, and service
definitions, if applicable. Package names below define the intended boundaries.

| Repository | Packages |
| --- | --- |
| Platform Services | `k2-bootsplash`, `k2-system`, `k2-data-layout`, `k2-network`, `k2-application-settings`, `k2-boot-cleanup`, `k2-unlocked-ngnix-config`, `k2-hardware-bus` (OpenRC service and recovery policy) |
| Mainsail | `k2-unlocked-mainsail` |
| Fluidd | `k2-unlocked-fluidd` |
| Klipper | `k2-unlocked-klipper` |
| Hardware Bus | `k2-unlocked-hardware-bus` (native transport executable) |
| Moonraker | `k2-unlocked-moonraker` |
| Camera | `k2-unlocked-camera` |
| Touchscreen | `k2-unlocked-touchscreen` |
| Creality Bridge | `k2-unlocked-creality-bridge` |
| Config | `k2-unlocked-config` (printer profiles and shared macros) |

A repository can produce multiple packages with independent versions.
Platform Services does not require one Git repository per service. Developer
Boot includes only the packages selected for that build.

| Configuration | Owner |
| --- | --- |
| Printer profiles, macros, hardware fragments | Config packages |
| Platform service defaults and OpenRC definitions | Individual Platform Services package |
| Application defaults and service definitions | Owning application package |
| Active settings, calibration, credentials and user files | Persistent printer storage; never package-owned |

See the [firmware filesystem layout](../development/firmware-assembly-layout.md)
for installation paths and [protected storage](../stock-creality/preservation-map.md)
for preservation boundaries.

## Versions and compatibility

| Version | Meaning |
| --- | --- |
| Distribution | K2 Unlocked firmware release |
| Platform | Kernel, Alpine, runtime and system build identity |
| Platform compatibility generation | Interface and runtime contract required by component packages |
| Component | Independent application or service release |
| APK revision | Packaging-only changes, for example `2.15.0-r1` |

Each firmware image provides an immutable platform compatibility marker.
Packages declare the required generation and runtime dependencies. The
distribution manifest selects an exact, tested combination of versions and
artifact digests. A component's own major version does not by itself trigger
a major distribution upgrade.

K2 System offers a [full firmware upgrade](../development/firmware-upgrades.md)
on stable when newer full firmware changes the Alpine version, kernel release,
or exact production Platform version. The same major-scoped APK feed remains
valid. The selected firmware release channel controls discovery: Stable offers
stable releases, Beta offers beta or stable, and Alpha offers alpha, beta or
stable. K2 System offers the highest eligible strictly newer signed release.
Testing releases can be offered even when the base is unchanged. The installed
APK repository remains independent of this preference. The distribution major alone does
not determine eligibility. Bootloader and peripheral firmware are outside
ordinary package updates.

## Package repository

The distribution publishes approved packages and signed indexes through
GitHub Pages. Complete firmware images and historical component artifacts
remain in GitHub Releases.

Each major Platform version has a stable URL. The revision counter advances
across minor and patch releases in that major. New majors receive separate
channels; previous channels remain available.

```text
apk/
├── keys/k2-unlocked.rsa.pub
├── v1/armv7/
│   ├── Packages.adb
│   └── *.apk
└── v2/armv7/
    ├── Packages.adb
    └── *.apk
```

Architecture-independent packages are included in the ARMv7 index.
Use the index format supported by the pinned target APK version. APK v3
uses `Packages.adb`. Each printer subscribes to its own platform generation
and selected channel, never a rolling upstream branch.

After verifying the feed, Pages reads each APK's source repository and
release tag from the staged manifest. It collects the current GitHub release
descriptions and writes `release-notes.json` beside `Packages.adb`.
APKs from the same repository and tag share one description and list
their individual target versions. Different tags remain separate. Stable
uses published descriptions. Testing Pages also reads component drafts.
Edit a component release and rerun the appropriate Pages deployment to
refresh the touchscreen notes. The signed APK bundle stays unchanged.

The firmware includes the trusted release public key in `/etc/apk/keys/`
and repository configuration in `/etc/apk/k2-unlocked.repositories`. Production private
keys remain outside component repositories and printer images.

## Firmware assembly

The distribution installs pinned APK packages into the staged Platform
root filesystem using APK and a verified local repository before packing
the firmware slot. It preserves the installed package database and world
state so APK recognizes the files and versions on first boot. The image
includes all required dependencies and needs no network access to complete
initial package installation.

Package updates persist in the active slot's writable layer. Replacing
that slot with a new firmware image replaces its package state; shared
printer data remains separate.

See [package releases](../release-orchestration/package-releases.md) for the
publication workflow and [software updates](updates.md) for
installation and recovery on a printer.
