# Owner content inventory

The review uses umbrella develop and the components selected by the
`v4.1.0-beta.1` draft. The candidate manifest establishes inclusion, not
publication or field qualification. The release was still a draft at review.

| Owner question or area | Action and destination | Maintainer and evidence | Scope and priority |
| --- | --- | --- | --- |
| What hardware does it support? | Move Platform compatibility overview; keep installer | Platform compatibility check; umbrella install guide | K2 Plus and K2 Pro, check release requirements. P0 |
| How do I install and go back? | Keep installation and switch guides, add stable Pages routes | Umbrella guides, Platform installer and slot state | Release-specific; switched slots share data. P0 |
| What happens during setup? | Add setup and recovery guides; move illustrated wizard guide | Touchscreen first-run state and tests; Fluidd and Mainsail restart controls | Restart return source-checked, end-to-end recovery pending. P0 |
| How do I print and tune? | Add printing guide; move the touchscreen controls, file gallery, mapping, live tuning, and skip-object guides | Touchscreen selected source; Klipper and Moonraker control APIs | Some controls need compatible file metadata or idle state. P0 |
| How do CFS, RFID, and refill work? | Move CFS guides and link them from printing | Klipper CFS; touchscreen CFS, RFID, mapping, and refill guides; Config model defaults | Driver-dependent RFID; exact material and color match for refill. P0 |
| What can I see from a browser? | Keep Fluidd and Mainsail as upstream developer links; cover both owner surfaces | Touchscreen WebUI settings, distribution web policy, Moonraker | Packaged interfaces and default selection. P0 |
| What can the camera do? | Add monitoring guide; move detection and storage previews | Camera capture/stream docs; Platform Services time-lapse; Print Watch and Klipper tests | Local camera, beta debris, alpha failed-print, qualified CFS encoder. P0 |
| How do I use Creality Print or Cloud? | Rewrite into one LAN/cloud guide | Bridge registration, packaged modes, selected touchscreen controls | Optional; official key export and LAN discovery; client refresh untested. P0 |
| Can I enable SSH? | Add owner guide; link operational details upstream | Touchscreen first-run and Features controls; Platform Services Dropbear preparation | Persistent provisioned credentials; password-change procedure pending. P0 |
| How do updates work? | Add owner update guide; keep engineering docs for implementation | Package Feed, distribution updates, K2 System and selected touchscreen | Signed package plan vs full firmware; stable feed not yet populated. P0 |
| What happens to my data? | Add storage and settings guide; keep stock preservation map as developer reference | Data Layout, Application Settings, boot tools and updater | Shared settings and backups differ from firmware slots. P0 |
| What about Cartographer, DXC2 and FlowTech? | Add Cartographer setup; move fitted-accessory guides | Config Cartographer profiles, Klipper plugin, touchscreen hardware settings | USB, correct coil offset, model fit; no approved printable cover link yet. P1 |
| What does the kernel and Alpine base add? | Move three owner-facing Platform guides | Platform feature docs and pinned base | USB/CAN, network/time, Dropbear/SFTP, RAM logs, H.264/G2D and optional zram; capability depends on build and application. P1 |
| How fast is it? | Keep measured comparison and expose a Pages route | Umbrella December K2 Plus workload captures | 4.0.0-beta.1 vs 1.1.8.0, one printer, separate from selected candidate. P1 |
| What else is in the firmware? | Link engineering architecture upstream | Platform Services: k2-system, k2-data-layout, k2-application-settings, k2-network, k2-ssh-prepare, boot splash and cleanup, time-lapse; Package Feed and config define release inputs | Developer Boot and build internals belong in developer docs. P2 |
| Does it need an account or retain stock code? | Expand FAQ and retain affiliation language | Umbrella disclosures, Bridge modes, installer scope | Host software and retained controller firmware are separate. P0 |

## Follow-up before publication

- Validate the stalled wizard return, Cartographer detection and offsets, account
  registration and refresh, and actual update behavior on the release chosen
  for publication. Use sanitized screenshots for Bridge and SSH where available.
- Verify exact external links and component README redirects after the umbrella
  Pages routes are approved. Review the final release manifest and check that
  all public wording matches the package maturity and supported models.
- Add the Cartographer cover as a link in the Cartographer guide when its
  maintainer supplies the approved file or destination.

## Owner route coverage

The component pages below use the reviewed
`review-v4.1.0-beta.1-r3` component notes and selected source pins. They describe
the draft candidate, not public release availability.

| Question | Implemented route | Evidence |
| --- | --- | --- |
| What controls motion, homing, or probing? | `klipper.html` | K2 Klipper r3, selected `f5583de` |
| Why are my thumbnails or files still loading? | `moonraker.html` | K2 Moonraker r3, selected `fd50c9f` |
| Where is the CFS card and how do I map a job? | `fluidd.html`, `mainsail.html`, `printing.html` | Fluidd and Mainsail r3, `a118e49` and `24a8205`; touchscreen selected `bf1dcfd` |
| How do I open the camera, and what is the viewer limit? | `camera.html` | K2 Camera r3, `c21a516` |
| How do I enable detection and respond to an alert? | `print-watch.html` and the two touchscreen detection guides | Print Watch models r3, selected source `47c7265`, touchscreen `bf1dcfd` |
| How do I record or export an MP4? | `timelapse.html` | Platform Services r3, selected `1d1b8951`, and touchscreen storage controls `bf1dcfd` |
| Which services manage settings, storage, network and boot selection? | `platform-services.html` | Platform Services r3 and selected `1d1b8951` |
| Where do I keep local tuning and which hardware profiles apply? | `config.html`, `cartographer.html` | Config r3 and model profiles; selected touchscreen Hardware controls |
| Which features work in LAN and Cloud modes? | `creality-bridge.html`, `bridge.html` | Bridge r3 and selected `2f64a083` registration docs; touchscreen `bf1dcfd` |
| Which updater path belongs to my change? | `package-feed.html`, `updates.html` | Package Feed r3, selected `36eaa84`; K2 System `1d1b8951` packages API and touchscreen `bf1dcfd` |
| Where do I get SSH access details and check compatible packages? | `ssh.html`, `updates.html#check-from-ssh` | Selected SSH help, K2 Network persistence, version 1 Unix socket and package plan handler |

## Illustrated journey coverage

The touchscreen captures were checked against the corresponding image files in
the pinned touchscreen source `bf1dcfd`. They are application demo or
simulator states. The web screenshots come from builds of the selected
Fluidd `a118e49` and Mainsail `24a8205` source. Chromium intercepted the
Moonraker requests with fixture data on loopback. The example G-code and
registration-key names are simulated file listings. No file with credentials
was used and no request was forwarded to a printer.

| Walkthrough | Captured screens and source | Confirmation, recovery, and remaining captures |
| --- | --- | --- |
| `walkthrough-first-print.html` | Pinned touchscreen first-run software, calibration, file preview and job history | Home and advancing progress are the success checks. The recovery branch links to the stalled wizard. One continuous setup-to-completion recording is still missing. |
| `walkthrough-multicolor.html` | Pinned Fluidd Jobs and Mainsail G-Code Files with a fixture job; pinned touchscreen mapping, CFS loading, active job and history | Shows where to check mapping and job status. A matching slicer upload, web CFS mapping dialog and finish of that same multicolor job still need captures. |
| `walkthrough-registration.html` | Pinned Fluidd and Mainsail configuration views populated with a simulated key filename; Bridge repo register, registered and Cloud-enabled example screens | Shows the exact upload folder and printer-side confirmation, with a wrong-folder recovery branch. Cloud app export, actual upload and remote device appearance still need sanitized captures. |
| `walkthrough-package-update.html` | Pinned touchscreen package-review and package-updated simulator screens | Shows both visible states and what to check after restart. Actual signed transaction and installed-version verification remain untested on a printer. |
| `walkthrough-wizard-recovery.html` | Pinned touchscreen reconnect and Home demo; both pinned dashboards rendering an intercepted Klipper configuration error | Shows the classification step and what ready looks like. A single matched restart and **Setup interrupted** return to the touchscreen still needs a capture. |
| `walkthrough-cartographer.html` | Pinned touchscreen offset editor and 3D bed mesh | Shows where to enter measurements and inspect bounds. A single sequence showing initial USB detection, calibration and saved mesh still needs a capture. |
| `walkthrough-print-watch.html` | Pinned touchscreen debris and failed-print alerts | Shows decisions next to each alert. A matched retry, resume or object-exclusion result still needs a capture. |

The six simulated web captures are under `site/content/user/images/walkthroughs/`.
The two Bridge repository captures come from `docs/images/registered.png`
and `docs/images/cloud-on.png`, with the registration button capture already
in the umbrella owner assets. The walkthroughs link to the full-size staged
images for narrow displays.

## Component navigation and detail routes

Primary sidebar: **Home → Get K2 Unlocked → Update → Features**. Owner’s guide,
FAQ and its recovery child, illustrated walkthroughs, Development, and Sponsors
follow. A component label opens its overview and displays its submenu. The
disclosure can also be toggled with the keyboard. The `features.html` index lists every component and guide. Its earlier anchors still resolve to the matching guide or component.

| Component route | Detail routes |
| --- | --- |
| `touchscreen.html` | Existing touchscreen feature routes generated from the canonical Markdown index |
| `platform.html` | `platform-overview.html`, `platform-kernel.html`, `platform-compatibility.html` |
| `klipper.html` | `klipper-homing.html`, `klipper-cfs.html`, `klipper-print-start.html`, `klipper-finish-cancel.html`, `klipper-motion-controls.html`, `klipper-runtime.html`, `klipper-cartographer.html` |
| `moonraker.html` | `moonraker-file-queue.html`, `moonraker-files-services.html` |
| `fluidd.html` | `fluidd-cfs.html`, `fluidd-print-dialog.html` |
| `mainsail.html` | `mainsail-cfs.html`, `mainsail-print-dialog.html` |
| `camera.html` | `camera-live.html`, `camera-stills.html` |
| `print-watch.html` | `print-watch-bed-debris.html`, `print-watch-failed-print.html` |
| `timelapse.html` | `timelapse-export.html` |
| `creality-bridge.html` | `bridge-modes.html`, existing `bridge.html` |
| `config.html` | `config-model-profiles.html`, `config-accessories.html` |
| `platform-services.html` | `platform-settings-controls.html`, `platform-storage-startup.html` |
| `package-feed.html` | `package-feed-review.html` |
| `faq.html` | Existing `first-run-recovery.html` |

Klipper baseline: upstream commit `e6c3e65fd583f2759f60dbec20a559e45d08fbd3`,
locally described as `v0.12.0-1330-ge6c3e65fd`. K2 behavior is checked against
`f5583de` and Config `9413aa12`. The homing page uses the selected source and
both selected profiles where older adaptation prose describes a fallback
without bottom preparation. Startup and end/cancel descriptions follow the
selected Config macros. No new live homing, motion, or performance comparisons
were run. The earlier capture and release-qualification gaps remain.
