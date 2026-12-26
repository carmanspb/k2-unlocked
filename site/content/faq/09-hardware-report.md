# Read-only hardware report

Creality has used different hardware in printers sold under the same model name. A hardware report helps me identify those differences and improve support for your printer.

You can collect a report on any stock Creality firmware version on a K2 Plus, K2 Pro or base K2. You don't need to install K2 Unlocked, run a kernel trial or open the printer. If you're already checking compatibility or installing K2 Unlocked, those tools can also provide a report.

## Where to find a hardware report

- **Compatibility check:** If the launcher or a prerequisite stops the check, look for a hardware report in the terminal. If you've run a kernel trial, the `--report` command includes the hardware report with the test results, even when the trial fails. You can also find it in `summary.txt` inside the saved results ZIP when restoration completes. See [get the compatibility check result](../get-k2-unlocked/01-kernel-compatibility.md#step-3-get-the-result).
- **Installation:** If the download launcher blocks installation because of your model or stock firmware version, or the installer stops with an error after collecting stock hardware details, it prints a hardware report in the terminal. If installation succeeds, you can collect the report separately using the downloaded installer.

If you already have a report, skip to [Share the report](#share-the-report). You don't need to run a second test or download another package.

### Collect a report using files you already have

If you haven't started a trial or installation yet, or you've finished and want a fresh inventory, use the appropriate command below in a root SSH session on the printer. Do not run these commands while a trial, recovery or installation is in progress.

**Compatibility check launcher (stock Creality):**

```sh
cd /mnt/UDISK/k2-unlocked/kernel-test && python3 kernel-test.py --hardware-report
```

**Firmware download launcher (stock Creality):**

```sh
cd /mnt/UDISK/k2-unlocked/installation && python3 setup.py --hardware-report
```

**Downloaded firmware package (stock Creality or K2 Unlocked):**

```sh
cd /mnt/UDISK/k2-unlocked/installation/package && python3 k2-install.py --hardware-report
```

The last command works after installation too, as long as you haven't removed the package. The report contains information from the running firmware, so note which system you were using. On K2 Unlocked, it also includes Wi-Fi status when available.

## Collect a report without downloading firmware

Use these instructions if you haven't downloaded either tool. The report mode does not modify either firmware slot or restart the printer. An inventory alone does not tell you whether K2 Unlocked will work on your printer.

### Before you begin

- Boot into stock Creality firmware and finish any active print.
- Make sure root SSH access is enabled on stock Creality firmware. Use the SSH credentials provided for your stock printer, not the K2 Unlocked credentials.
- Connect your computer to the same network as the printer. The printer also needs Internet access to download the report launcher from GitHub.

### Step 1. Connect to your printer

Open a terminal on your computer and run the following command, replacing `PRINTER_IP` with your printer's IP address:

```sh
ssh root@PRINTER_IP
```

Verify the host-key fingerprint against a trusted copy before accepting it. Enter your stock SSH credential when prompted.

### Step 2. Collect the hardware report

Run the following block in the printer's SSH session. It downloads only the report launcher into a separate folder in the printer's shared storage and runs it in read-only mode.

```sh
umask 077 &&
  mkdir -p /mnt/UDISK/k2-unlocked/hardware-report &&
  cd /mnt/UDISK/k2-unlocked/hardware-report &&
  python3 -c "from urllib.request import urlretrieve; urlretrieve('https://raw.githubusercontent.com/carmanspb/k2-unlocked-platform/main/compatibility-check/installer/install.py', 'kernel-test.py')" &&
  python3 kernel-test.py --hardware-report
```

The launcher prints a block starting with `--- Hardware report ---` and ending with `--- End hardware report ---`. The result is **Hardware report only**. This includes the printer model, stock firmware version, mainboard, display, detected devices and available controller firmware versions. Some details may show `unknown`. Leave those as they are.

No kernel or firmware package is downloaded. Nothing is uploaded automatically.

## Share the report

Open the [compatibility report form on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml) and select your printer model. Match the fields to what you actually ran:

| What did you run? | Compatibility result |
| --- | --- |
| Read-only hardware report | Hardware report only |
| Compatibility check | Passed, Failed or Inconclusive or interrupted, as reported by the trial; Blocked if a prerequisite stopped it before the trial |
| Installation | Based on what happened: Passed, Failed, Inconclusive or interrupted, or Blocked if a prerequisite stopped it |

If you collect a read-only report after installation to describe an installation outcome, choose **Installation** and describe what happened.

Copy the entire block from `--- Hardware report ---` through `--- End hardware report ---` from the terminal or the compatibility check's `summary.txt`. Review it before pasting it into **Hardware report**. Leave any `unknown` fields as they are.

Mention which stock firmware version you used if known, any replaced parts or connected accessories, and what you observed. Submit the report even if everything worked.

> [!NOTE]
> GitHub issues are public. Remove serial numbers, MAC and IP addresses, credentials and other personal details. Keep full logs, diagnostic ZIP files and backups private.

If the report fails or no hardware block appears, use the same form. Describe where it stopped, include your stock firmware version if known, and paste the relevant error with private details removed. Do not run a kernel trial or installer to collect a hardware report.

Type `exit` to disconnect from SSH when you're done.
