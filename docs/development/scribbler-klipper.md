# Test Klipper against Creality MCU firmware

Use this guide to check a firmware candidate before testing a printer. The
[integration workflow](../../.github/workflows/scribbler-klipper.yml) boots an ARM
Linux guest in RAM. It doesn't install firmware, change slots, contact a
printer, or start the touchscreen, Moonraker, or web interfaces.

## Emulation modes

The workflow has two distinct configurations. Both run the original main
and nozzle applications; the ARM guest also runs the selected original CFS
application. Neither configuration claims physical validation.

| Mode | Entry point | Motor, belt and side RFID controllers |
| --- | --- | --- |
| `protocol-model` | Regular component/release validation and manual case tests | Fast protocol models, no additional controller firmware inputs |
| `genuine-stock` | Midnight overnight workflow or its manual repeat | Original controller application binaries and verified virtual wire receipts |

The overnight caller explicitly selects `genuine-stock`, an exact Klipper
revision, and the `nightly` suite. Any missing application or incompatible
emulator fails the selected row. Regular tests do not use the additional
controller secrets, build the RV32 application emulator, or fall back from
an attempted genuine test.

## Release gate

After a selected full firmware candidate and its provenance are available on `develop`,
assembly calls the ARM guest suite for every channel. No extra deployment or
branch push is needed. A skipped selection creates no jobs. Manual runs use
a previous successful assembly. The host engine remains a separate control.

For package-only releases, a Klipper entry in `release_projects` triggers
five external-spool jobs. They boot the kernel pinned by that release and
the verified APK installation in a temporary test guest. The guest archive
is separate from the release assets. Other package-only releases skip the
suite. Full firmware builds run the matrix once even when Klipper changed.

The [release print](../../tests/scribbler/smoke.py) exercises the common build
area in three short layers. It uses 36 commands for the external spool and
47 with CFS, including three tool changes. Each printing guest starts with a
synthetic non-flat 11 × 11 default mesh in its temporary configuration.
Production START_PRINT homes and heats the printer, then selects the saved
mesh through the normal macro. The test checks all 121 readings, extrusion,
layer count and shutdown. A missing or replaced profile fails the check.
The release does not measure a new mesh or run the full sliced geometry.

One build supplies the emulator to 17 independent jobs. Each of the five
main/nozzle pairings runs an external spool and two direct CFS tests.
The Pro G32/G30 pairing uses two G30 CFS units in one row and four G32
CFS units in the other; the remaining eight direct CFS rows use one unit.
Two additional Plus jobs check motor calibration. Full guest validation queues
the four-unit and two-unit CFS scenarios first, followed by the
remaining CFS tests, external spool tests and calibration controls.
Each regular job gets its own runner. Regular suites run one at a time
within their own concurrency group, with up to 17 concurrent guest jobs
or five package-only or host jobs, subject to runner availability.

The regular emulator archive includes ARM QEMU, the ARM startup stub and
both host bus helpers. The genuine nightly archive additionally includes
RV32 QEMU; each configuration has a separate cache key. The cache key covers the runner architecture, Ubuntu version,
build script, the resolved Scribbler `main` commit, and `solo.c`. All firmware
validation and overnight runs use the latest reviewed Scribbler `main`, regardless
of the K2 Unlocked release channel. Each job
still verifies its own firmware inputs and prepares a fresh guest root.
The final table includes failed and missing rows even when a
job stops early. Assembly requires the entire matrix to succeed.

## Overnight full prints and interruptions

[Test firmware and Hardware Bus overnight](../../.github/workflows/nightly-klipper.yml)
checks every night at midnight in the `America/Detroit` time zone. A full
genuine matrix runs when the effective Hardware Bus source signature changes,
or when the weekly qualification is due. **Run workflow** always starts a
full manual run, including when testing new Creality applications, emulator
changes or scenarios. Ordinary config, platform, UI and unrelated Klipper
changes use regular validation instead.

The source signature uses Git blob identities at the exact source revisions
selected by the assembly or Klipper overlay, not package version strings or
the latest generic commit. It includes:

- The Hardware Bus daemon's native `src/` tree and Makefile, its runtime
  transport/client source and protocol integration patches.
- The selected bus-specific OpenRC service and readiness/recovery policy
  files, not the other Platform Services components.
- Klipper's `k2_hardware_bus*` client, `serial_485.py`, motor control
  and register map, CFS address/protocol/lifecycle and direct API/authority
  paths, external RFID transport, and the homing/Z-align files that directly
  acquire or query motor protection. Generic G-code parsing, print-watch,
  unrelated UI, config and documentation are excluded.

The [gate](../../tests/scribbler/nightly_gate.py) lists these paths explicitly.
A source error cannot be interpreted as unchanged. If a new direct bus
integration module is introduced outside the named groups, update the
gate as part of that integration.

The last successful full run remains qualified for seven days when its
effective signature is unchanged and no later attempt failed. A failed
or partial attempt never refreshes this timestamp. The same failed signature
does not launch every night: the next automatic full attempt is due after
seven days, or immediately after a relevant change. Use manual dispatch to
retry sooner. An overdue or unqualified skip is reported as such, not as a
successful qualification. The workflow records selection decisions, attempts
and complete results separately; only a successful result with all planned
genuine per-row receipts counts toward the weekly qualification.

The summary identifies the exact selected inputs:

- The latest change to `klippy/` on Klipper's `develop` branch.
- The Platform, configuration, Klipper, Hardware Bus and policy package
  versions in the latest retained successful full assembly on `develop`.
- The integration workflows, emulator build inputs, MCU firmware and print fixtures.

The suite checks the source overlay's Hardware Bus IPC version and requires
a real packaged daemon handshake. It does not substitute a new daemon or
change archived MCU firmware when the inputs are incompatible.

The overnight matrix requires genuine stock main, nozzle, CFS, motor,
belt (K2 Plus) and side RFID applications. The nightly emulator build
includes both ARM and RV32 targets from the same resolved Scribbler
source. Firmware inputs come from encrypted Actions secrets and pass
SHA-256 verification before each row. The emulator does not fall back
to modeled protocol replies if an input, controller, or qualifying
virtual plant is unavailable.

The full prints, motor controls, and interruption checks run separately
from release validation. The 46 nightly case rows share one
integrated emulator build. After the build, 25 independent rows and two
full-print calibration producers run in parallel. The 16 Plus and three
Pro adaptive fault rows wait only for their matching producer. A producer
that measures a valid mesh but fails during a later print phase can supply
its calibration artifact; its print verdict still fails. A missing or invalid
profile fails its dependent case rather than substituting a saved synthetic
mesh. Nonprinting standby daemon-loss cases require no calibration.

The nightly jobs have no artificial parallel cap and do not stop remaining
cases after a failure. GitHub schedules jobs according to available standard
runner capacity. Genuine jobs use a 320-minute guest wall budget, a 340-minute
exercise step, and a 350-minute job limit. Regular validation retains its
63-minute exercise and 75-minute job limits and separate concurrency group.

The verified 023 application runs on the main motors in all nightly rows.
Two representative CFS print rows also use the distinct 022 extruder
application, one per printer model. Those mixed rows do not qualify an
all-022 main-motor topology. The full cold print measures the normal bed
mesh; it does not use the release smoke test's saved mesh. Fault prints
use the existing short CFS print geometry and production adaptive probing.
The calibration artifact includes the actual measured default profile,
exact selected input fingerprints, and captured serial evidence. The verifier
matches every one of the 121 contact coordinates to the stored matrix and
rejects mismatched source, firmware, config, or geometry. Each fresh fault
guest requests `CALIBRATE=1` with its actual first-layer bounds, then verifies
that the smaller measured grid covers those bounds without replacing the
default profile.

A shared-boot grouping is a separate optimization. The candidate groups
retain all 46 independent case verdicts while reducing setup episodes from
46 to 41. They are not enabled until each case has a distinct receiver
window, a verified fresh authority boundary, and no pending actor or lease.
Terminal faults retain fresh guest state. Packing fresh boots in one runner
requires measured duration and does not replace parallel group scheduling.


| Printer and filament | Additional checks |
| --- | --- |
| K2 Plus external spool | Sensor runout, refill, resume, cancel while printing and restart |
| K2 Pro G32/G30 external spool | Cancel while paused, restart, pause and resume |
| K2 Plus CFS G32/153 | Conflicting commands during a tool change, pause and resume |

All three interruption cases cancel twice during warmup and check cleanup
before restarting the same file. The small- and zero-offset controls
require the genuine motor application's actual calibration parameter
readback, not a canned reply.

### Hardware Bus fault cases

The overnight guest suite adds selected fault cases to the existing one-CFS
smoke print. The manual `bus-faults` suite runs the 17 protocol-model
fault rows without additional controller firmware. The three cases that
alter an actual stock motor response (timeout, duplicate, late) run only
in genuine nightly mode. Neither changes the normal release suite. Fault stimuli run in the test process or guest only;
no production service exposes a fault injection API.

| Test | Disturbance and required outcome |
| --- | --- |
| `startup-cfs-delay` | Corrupt one candidate, delay its genuine stock CFS response, verify readiness and complete the print. |
| `standby-crc` | Disturb a periodic motor read after a completed print; recover the original response and complete a second print. |
| `standby-mdly` | Offer finite unrelated chatter after a completed print. Verify the original reply without replay, a fresh clean protection query, unchanged healthy connection and advancing completions before a second full print. This is standby service continuation, not a required extended-hold recovery. |
| `active-crc`, `active-chatter` | Disturb an active periodic motor read; verify the original response and finish the same print. The chatter case also checks the optional side-reader outcome. |
| `active-storm` | Sustain representative unknown/corrupt frames across an admitted motor read; require protective shutdown without unverified continuation. |
| `active-motor-timeout` | Withhold one healthy response emitted by the real motor application; require a typed timeout and protective stop. |
| `active-motor-duplicate` | Deliver two copies of one actual motor protection response; require typed ambiguity and protective stop. |
| `active-motor-late` | Return the actual withheld protection response only after the guest confirms expiry and protective stop; require revoked authority to stay revoked. |
| `tool-change-cfs-delay` | Delay a genuine CFS state response during an actual tool change; complete the original operation and the print. |
| `tool-change-protection` | Trigger the existing modeled protection input during a long CFS lease; require actual emergency commands and shutdown responses from both standard MCU sockets without overlapping shared-bus motor verification. |
| `tool-change-jam` | Jam slot B through the existing CFS mechanical model; require a slot-B feed-path recovery pause, not an unrelated system shutdown. |
| `standby-daemon-crash`, `standby-daemon-hang` | Kill or stop the actual packaged daemon at verified standby; require its current explicit fail-stop outcome. |
| `standby-daemon-restart` | Explicitly stop and restart the paired services at verified standby without clearing the journal; require a fresh daemon instance and a completed print. |
| `active-daemon-crash`, `active-daemon-hang` | Kill or stop the actual packaged daemon during motion; require protective shutdown and no continuation with stale authority. |

The report distinguishes a verified original response and completed print,
a protective shutdown, and an actionable filament pause. Actor receipts,
receiver traces, the persistent daemon log and Klipper's actual state are
required for the applicable outcome. Active protective failures also require
CRC-verified emergency commands and shutdown responses on both existing
standard MCU serial sockets. The observer decodes each MCU's actual firmware
identify response with the packaged Klipper parser. Storm and GPIO proofs
use byte offsets observed before injection. Daemon signal cases verify the
single observed MCU session, an emergency command after motion commands, and
a fresh post-signal ACK drain; they do not assign a physical timestamp to
raw serial bytes. Raw captures stay in the test workspace; only the receipt
is published. Sending an injection alone does not
prove that the receiver saw it. Genuine nightly rows fail if the
independent controller receipts lack the expected firmware, endpoint,
CRC-valid request and reply, source-timed T113-to-main-motor UART
evidence, or qualified virtual motion. Timing receipts include actual
source/delivered/mirrored bytes and receive-idle boundaries. The source
model records overlapping transmissions; this is not electrical
collision qualification. The actual
motor application supplies the response for timeout, duplicate and late
tests. The test actor only alters delivery of that response.

Physical motors, sensors, motion loads, and filament paths remain
virtual. These tests do not establish physical electrical timing, feeder
containment, cutting or touchscreen behavior. A firmware-generated
motor-register fault is distinct from suppressing an actual reply and
requires its own verified physical-fault input. A successful paired
service restart is distinct from automatic recovery after an expired
lease or daemon crash. The report lists remaining gaps separately.

The [historical coverage registry](../../tests/scribbler/nightly_coverage.py)
tracks 22 Hardware Bus, seven RFID, 12 recovery, feeder, and thermal
obligations. One independent native contract job runs the selected Hardware
Bus source, selected production policy, and selected Klipper source in
parallel with the genuine firmware matrix. It runs native C/PTY tests and
explicit application regression selectors. The [host contract registry](../../tests/scribbler/host_contracts.py)
identifies each required test; the verifier checks exact successful test IDs,
source revisions, and log hashes. Host contract success establishes parser,
IPC, journal, policy, or application behavior only, not actual stock-device
or virtual plant behavior. The full qualification gate rejects a passing
subset when required emulation evidence is missing. In particular:

- [#292](https://github.com/carmanspb/k2-unlocked/issues/292) and
  [#293](https://github.com/carmanspb/k2-unlocked/issues/293): representative
  injected bus storm and actual protected stop differ from the stock Y-belt
  controller generating a storm during a second print with three G32/153
  CFS units and slots 4 to 5. The latter requires its own virtual physical
  condition and actual stock response evidence.
- [#313](https://github.com/carmanspb/k2-unlocked/issues/313): malformed or
  missing protection queries are separate from a fault register asserted by
  actual motor firmware. The latter requires the real encoder/stall path.
- [Klipper #181](https://github.com/carmanspb/k2-unlocked-klipper/pull/181):
  the two- and four-unit genuine baseline rows observe rejection of a real
  print start while discovered CFS units are initializing, without loading
  a job or changing the operation. Forced late preloading and fourth-unit
  failure require separate actual virtual inlet and feeder conditions.
- [#299](https://github.com/carmanspb/k2-unlocked/issues/299): the old tail and
  new inlet must coexist in a virtual physical path with distinct ownership.
  A single-filament-path model does not establish this scenario.

The additional genuine three-unit historical second-print row verifies slots 4 to 5 and two real print traces; the four-unit startup row verifies scoped link loss/reappearance and admission rejection. The startup owner-loss row has its own exact CFS identity/no-motion scope and requires a held actual A2 response, revoked owner and no later transmission; it cannot qualify normal motion. The source-refill row requires the opt-in CFS plant source and observed runtime segment capability before exercising actual old-tail and new-inlet state. Missing plant capability fails that row without stopping independent jobs. These cases do not prove the actual belt overflow, forced delayed preload, or physical machinery.

The virtual plant and sensors remain a model; physical electrical collision,
mechanical cutting and containment, and touchscreen behavior require separate
qualification. Cartographer requires its own USB scanner firmware and probe
model; the existing Eddy model is not a substitute.

## Choose what to run

| Engine | What runs | What it verifies |
| --- | --- | --- |
| `guest` | Candidate kernel, appended device tree, ARM Python environment, packaged Klipper, and model defaults | Linux startup, UART routing, MCU connection, and the selected Klipper test |
| `host` | Candidate Klipper Python source on the runner with a native C helper and virtual serial paths | The same test without the ARM Linux guest, to help isolate regressions |

Both engines start separate Scribbler processes with `-kernel` for the original
main and nozzle **application binaries**. These tests don't run the original
controller bootloaders or flash an MCU. In regular protocol-model mode, the
motor, belt and side RFID replies are modeled. Genuine nightly mode executes
the original controller applications under test. Sensors, heaters, geometry,
motor loads and filament motion remain virtual in both modes. The ARM guest
runs original CFS applications with Scribbler's replacement loader; the host
uses a simulated box. The tests can't establish physical clearances, electrical
collision behavior, stall protection, heater safety, or mesh accuracy.


The independent Platform kernel workflow covers the broader panel and radio
matrix. This workflow uses one panel per model and groups printers with the
same MCU wiring. The K2 Plus reference is the F008 C13 profile. The K2 Pro
uses the F012 template. Proposed Pro MCU pairings don't establish which
combinations shipped. The G50 applications identify as GD32F502. The guest
selects the Cortex-M33 model for each G50 chip independently.

## Prepare the inputs

1. Find a successful **02 Assemble selected firmware candidate** run on
   `develop`. Use its numeric run ID while its `firmware-candidate` artifact
   is available. The workflow checks the ZIP, `boot.img`, and `rootfs.ext4`
   against their checksums. A single candidate fixes the kernel, Klipper,
   and configuration versions for every row.
2. Obtain the following files from an authorized Creality firmware extraction
   under `usr/share/klipper/fw`. Check their SHA-256 values against
   [the pinned applications](../../tests/scribbler/profiles.py). Keep the
   binaries outside Git and log archives.

   | Model | File | Actions secret |
   | --- | --- | --- |
   | K2 Plus | `F008/mcu0_140_G32-mcu0_022_000.bin` | `K2_MCU_PLUS` |
   | K2 Pro | `F012/mcu0_120_G32-mcu0_003_000.bin` | `K2_MCU_PRO32` |
   | K2 Pro | `F012/mcu0_120_G50-mcu0_005_000.bin` | `K2_MCU_PRO50` |
   | K2 Pro | `F012/noz0_130_G50-noz0_025_000.bin` | `K2_MCU_HEAD50` |
   | Both | `cfs/cfs0_050_G30-cfs0_000_150.bin` | `K2_CFS_150_1` through `K2_CFS_150_8` |
   | Both | `cfs/cfs0_050_G32-cfs0_000_153.bin` | `K2_CFS_153_1` through `K2_CFS_153_8` |
   | Both | `noz0_130_G30-noz0_021_000.bin` in either model folder | `K2_MCU_HEAD30` |

3. For Actions, store the unwrapped Base64 of each required application
   in its repository secret. For example, from the directory containing
   the F008 and F012 folders, use the GitHub CLI with maintainer access.

   ```sh
   base64 -w0 F008/mcu0_140_G32-mcu0_022_000.bin | gh secret set K2_MCU_PLUS -R carmanspb/k2-unlocked
   ```

   For each larger CFS application split the unwrapped Base64 string into
   30,000-character chunks. Store them in order starting at 1. The eighth
   chunk contains the remainder. Never print the chunks or upload them as artifacts.

   A missing file or digest mismatch fails the affected jobs. The workflow
   never falls back to a protocol dictionary. Local runs read the files
   from a directory instead.

## Run the matrix

1. Open **Actions → Test Klipper with Creality MCU firmware in Scribbler**.
2. Select **Run workflow** on a trusted branch. Enter the candidate run ID.
3. Choose the printer model, engine, and suite. Start with `K2Plus`,
   `guest`, and `solo`. Select `all` for both model and suite to cover
   all profiles. Choose `host` in a separate run for a control.
4. Open **Summary** and check the row for each main and nozzle firmware pair.
   Each profile runs in a fresh job. The workflow builds QEMU once, runs at
   most 17 guest tests concurrently, and lets other jobs finish after a failure.

| Suite | Required evidence |
| --- | --- |
| `smoke` | Full release matrix with short prints, saved mesh verification and both startup controls (guest only). |
| `smoke-solo` | Short external-spool prints used for package-only Klipper checks (guest only). |
| `solo` | Actual three-layer OrcaSlicer print with external spool, production START_PRINT and normal END_PRINT on all pairings. |
| `cfs` | Actual two-color three-layer print through BOX_PRINT_INFO, BOX_PRINT_START, START_PRINT, three real tool changes, and normal END_PRINT. |
| `all` | Both suites and two K2 Plus startup controls. The small-error case uses 0.15° for X, Y, Z, Z1 and 0.06° for the extruder. The zero-error control must observe calibration rejection before motion. |

The [full print fixtures](../../tests/scribbler/fixtures/) come from OrcaSlicer. Every printing job runs production START_PRINT
and normal END_PRINT. Only the overnight lifecycle jobs first cancel during the actual
bed wait using two overlapping webhooks requests. The test requires one cleanup, a closed virtual SD file,
no actual model layer, and all heater targets off. Representative jobs then restart the same
file and check production homing and mesh, guarded calibration and print
requests, pause/resume, filament use, and normal END_PRINT. The representative
external-spool runout test uses Scribbler's actual filament-presence input
through QMP. It does not claim to qualify CFS tail exhaustion/automatic
refill, physical filament motion, or every possible interruption timing.
Tests use K2 Unlocked's guarded calibration entry points, not unrestricted
upstream calibration primitives.

A missing result, incomplete evidence, or different candidate versions across
jobs fails the summary. Guest CFS jobs require actual cold discovery of
each distinct unit identity and matching physical toolhead transitions:
empty → first unit A → empty → last unit B → empty → first unit A → empty → last unit B.
The four-unit fixture uses logical slots 0 and 13, but resolves the physical
unit by the identity that Klipper actually discovered rather than assuming
an enumeration order. Slot selection alone can mean preload. Feed timeouts and zero simulated cutter strokes appear as caveats.
Neither indicates a verified physical cut.
Download `firmware-validation`, `klipper-validation` or `host-klipper-validation`
for the consolidated table and `verdict-*` for versions, image hashes, and checkpoints. Inspect
`evidence-*` for serial output, Klipper and chip logs, and command lines.
Review logs before sharing them. A host pass can't confirm kernel behavior.

## Reproduce a row locally

Use Linux with Python 3.12, Git, Bash, GCC, and the packages listed in the
workflow's build and preparation steps. Run from the distribution checkout.
Set `CANDIDATE` to the absolute path of the extracted Actions artifact and
`MCU_DIR` to a directory containing the verified bare application filenames.
Use only trusted candidate archives. Run these fixtures only in the emulator.

1. Set up an empty workspace and build the emulator from the current
   `develop` branch. Pass `main` to build the stable branch instead.

   ```sh
   probe="$PWD/tests/scribbler"
   work=$(mktemp -d)
   cd "$work"
   bash "$probe/build.sh"
   ln -s "$MCU_DIR" firmware
   python3 "$probe/profiles.py" unpack "$CANDIDATE"
   bash "$probe/prepare.sh"
   ```

2. Select one row. The example uses the K2 Plus external spool job.
   For a host control, replace `guest` with `host` and install the Python
   dependencies as in **Install host-only Python dependencies**.

   ```sh
   export ROW
   ROW=$(python3 "$probe/profiles.py" matrix K2Plus guest solo | jq -c '.[0]')
   python3 "$probe/guest.py" && OUTCOME=success python3 "$probe/report.py" record
   ```

3. Confirm the JSON verdict contains `"passed": true`. Check `serial.log`
   for the kernel release and `K2 EXIT 0` on a guest run. Use a fresh workspace
   for each repeat. You can unpack `emulator.tgz` from the build job in place
   of rebuilding on a compatible runner.

## Extend a profile

1. Review [the Scribbler build inputs](../../tests/scribbler/build.sh) and
   [profile definitions](../../tests/scribbler/profiles.py). Verify the MCU
   family, application flash layout, and wiring independently. Keep unknown
   families outside the executable matrix.
2. Add the machine profile, board bus, and panel selection in
   [the launcher](../../tests/scribbler/guest.py). Add any required secret
   to the verification step. Keep the test short and explicit about what
   the [exercise](../../tests/scribbler/exercise.py) must observe.
3. Run `python3 -B -m unittest discover -s tests/scribbler` from the
   repository root. Check a known working profile and a negative control.

Both MCU processes use Scribbler's `-icount shift=3,sleep=on,align=on` and
`line-rate=on`. The guest and MCUs share `SCRIBBLER_CLOCK_FILE` with the
launcher default lag limit of 20. A native host process follows wall time,
so its MCUs use a lag limit of 1. The base, probe, and busy factors are 1.
Keep these settings fixed when comparing builds. A missed deadline is a
failure to investigate, even if a later run succeeds.

### Manual candidate diagnostics

To collect genuine test evidence before a Scribbler change reaches `main`,
run the nightly workflow manually from its trusted branch with the exact
open, same-repository Scribbler PR head and PR number. The workflow verifies
the current PR head, builds that immutable revision, and records the run as
diagnostic-only. It does not refresh the weekly qualified timestamp or
allow a beta to escape the full coverage gate. Scheduled builds and regular
release checks retain their original source selection.
