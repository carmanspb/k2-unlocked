# Kernel compatibility-check features

The compatibility check helps identify [kernel startup and basic hardware problems](02-platform-kernel.md) on your K2 Plus or K2 Pro before [installing K2 Unlocked](../../guides/install.md). It tests the selected kernel on the printer itself and produces a readable result with supporting logs.

## Printer support {#printer-support}

| Printer | Status | What has been tested |
| --- | --- | --- |
| K2 Plus | Tested | Extensively tested with K2 Unlocked firmware. |
| K2 Pro | Basic boot checks only | Kernel startup and base system loading have been tested. Printing and printer features still need testing. |
| K2 | In development | Kernel support is in development. Installation is not supported yet. |

## Checks before making changes

The tool checks the printer model, stock boot setup, downloaded files, and available firmware slots before staging a test. Unsupported setups are refused before writing the test payloads.

## Temporary boot with the original firmware preserved

The check uses the inactive firmware slot and requests a single test boot. The firmware you started from stays in place and remains the saved default. Either A or B can be the starting slot.

The partition layout, bootloader itself, and factory identity storage remain intact. If the test hangs, a power cycle should return to the original firmware when the temporary request has been consumed and the normal boot path is healthy.

## Backup and verified restoration

Before staging, the tool backs up the inactive slot's kernel and root filesystem. It reads back the test writes to verify them. After the original firmware returns, reporting restores the backed-up contents and checks the restoration before removing recovery files.

## Limited writes during the test

The test uses a RAM workspace and a read-only test filesystem. Shared printer storage is checked read-only, with journal replay disabled. Motors and heaters remain inactive.

Staging still writes to the inactive firmware slot; this is not a memory-only test.

## Startup and hardware checks

The check verifies the running kernel, selected hardware description, test filesystem, and read-only access to printer storage. It also records available CPU cores, visible memory, and startup messages to help explain failures.

## Touchscreen verification

The display presents five targets for you to tap. This [checks touch input on the physical printer](02-platform-kernel.md#touchscreen-and-correct-colors). If you skip the targets, the test continues after five minutes and reports touch input as unverified.

## Clear results tied to the tested kernel

The report identifies the kernel version and shows which checks passed, failed, or could not be verified. An overall result distinguishes a completed pass from a failure or inconclusive test.

A pass covers the checks performed. It does not certify printing, motion, heating, camera capture, every accessory, or the complete installed firmware.

## Downloadable diagnostic report

A completed check saves a results ZIP containing a short summary, individual results, and available startup logs. The printer does not upload it.

Keep the ZIP for your records. It includes your printer's serial number, MAC address, and risk acknowledgment. Don't post the full archive. Share only the relevant result or a short redacted excerpt.

## Volunteer or share a result

K2 Pro boot checks don't tell us how the printer behaves in everyday use. Its configuration or specific features may need adjustments. If you have a K2 Pro, [help test real printer functions](../../home/Want-to-help.md#help-test-k2-pro-functionality), including homing, a print from start to finish, the touchscreen, or CFS if fitted. Base K2 owners can [get in touch about bringing up support](https://github.com/carmanspb/k2-unlocked/discussions) without installing an unsupported build.

Use the [printer compatibility form](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) to volunteer or report a passed, failed, or inconclusive kernel check. Include your model and any build or board versions you already know. You don't need a test run or logs to volunteer. If the form isn't available, use [GitHub Discussions](https://github.com/carmanspb/k2-unlocked/discussions).

Run only a check offered for your exact setup. See [printer support](#printer-support) for the current status.

## Cleanup after recovery

Once restoration is verified and the report is saved, the tool removes downloaded images, backups, and temporary recovery state. It leaves the launcher and reports for you to keep or delete. Incomplete recovery retains its files so cleanup does not remove a needed backup.

## Risk remains

These protections reduce risk, but recovery is not guaranteed. The check writes to printer storage and runs a kernel on real hardware; failures can cause data loss, prevent startup, or damage hardware. The [compatibility-check guide](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/user-guide/kernel-compatibility.md) contains the risk notice, instructions, and recovery steps.
