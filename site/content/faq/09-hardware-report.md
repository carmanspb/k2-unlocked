# Read-only hardware report

Creality has used different hardware in printers sold under the same model name. A hardware report helps me identify those differences and improve support for your printer.

You can collect a report on any stock Creality firmware version on a K2 Plus, K2 Pro or base K2. You don't need to install K2 Unlocked, run a kernel trial or open the printer. The report reads hardware information from the running stock system and does not modify either firmware slot or restart the printer. It does not tell you whether K2 Unlocked will work on your printer.

## Before you begin

- Boot into stock Creality firmware and finish any active print.
- Make sure root SSH access is enabled on stock Creality firmware. Use the SSH credentials provided for your stock printer, not the K2 Unlocked credentials.
- Connect your computer to the same network as the printer. The printer also needs Internet access to download the report launcher from GitHub.

## Step 1. Connect to your printer

Open a terminal on your computer and run the following command, replacing `PRINTER_IP` with your printer's IP address:

```sh
ssh root@PRINTER_IP
```

Verify the host-key fingerprint against a trusted copy before accepting it. Enter your stock SSH credential when prompted.

## Step 2. Collect the hardware report

Run the following block in the printer's SSH session. It downloads only the report launcher into a separate folder in the printer's shared storage and runs it in read-only mode.

```sh
umask 077 &&
  mkdir -p /mnt/UDISK/k2-unlocked/hardware-report &&
  cd /mnt/UDISK/k2-unlocked/hardware-report &&
  python3 -c "from urllib.request import urlretrieve; urlretrieve('https://raw.githubusercontent.com/carmanspb/k2-unlocked-platform/main/compatibility-check/installer/install.py', 'kernel-test.py')" &&
  python3 kernel-test.py --hardware-report
```

The launcher prints a block starting with `--- Hardware report ---` and ending with `--- End hardware report ---`. The result is **Inventory only**. This includes the printer model, stock firmware version, mainboard, display, detected devices and available controller firmware versions. Some details may show `unknown`. Leave those as they are.

No kernel or firmware package is downloaded. Nothing is uploaded automatically.

## Step 3. Share the report

1. Open the [compatibility report form on GitHub](https://github.com/carmanspb/k2-unlocked/issues/new?template=printer_compatibility.yml).
2. Select your printer model, **Inventory only** for **Compatibility result**, and **Read-only hardware report** for **What did you run?**.
3. Copy the entire hardware report block from the terminal, including both markers. Review it before pasting it into **Hardware report**.
4. Mention any replaced parts or connected accessories in **What did you observe?**, then submit the report.

> [!NOTE]
> GitHub issues are public. Remove serial numbers, MAC and IP addresses, credentials and other personal details. Keep full logs, diagnostic ZIP files and backups private.

If the report fails or no hardware block appears, use the same form. Describe where it stopped, include your stock firmware version if known, and paste the relevant error with private details removed. Do not run a kernel trial or installer to collect a hardware report.

Type `exit` to disconnect from SSH when you're done.
