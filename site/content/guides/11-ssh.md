# Enable SSH on your printer

SSH gives you a root shell for administration and troubleshooting. Enable it on a trusted local network when you need it.

## Turn on SSH

During first-run setup, connect the printer to your network and turn on **SSH** under **Software features** if your build offers the switch. Continue through the wizard and confirm your selections to apply them. After first run, open **Settings → Features** and turn on **SSH** there.

## Verify access

Find the printer’s IP address in its network settings. From a computer on the same network, connect with:

```sh
ssh root@PRINTER_IP
```

Replace `PRINTER_IP` with the address shown on the printer. If you need the connection details, tap **?** next to **SSH** on the printer’s **Features** tab. Keep the displayed credential private. At the terminal prompt, enter the credential for your printer. Verify that you connected to the expected printer with `hostname`, then use `exit` when you finish. Verify the host-key fingerprint through a trusted source before accepting it. If it changes unexpectedly, stop and check that you are reaching your printer.

Keep SSH on the local network, avoid forwarding its port from the internet, and turn it off again when you finish. The Platform service stores and reuses the provisioned credential and host key on persistent printer storage. It mounts a private runtime password file over the system password file. Changing the shell password has not been verified with this credential setup.

[Check for updates from SSH](08-updates.md#check-from-ssh) · [Owner guides](overview.md) · [First-run recovery](../faq/first-run-recovery.md)
