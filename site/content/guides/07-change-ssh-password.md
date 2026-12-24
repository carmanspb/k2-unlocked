# Change the Default SSH Password

K2 Unlocked supports changing the default SSH password using the tools already installed on the printer.

The new password persists across normal reboots.

> [!IMPORTANT]
> K2 Unlocked manages authentication through a persistent password
> hash. Do not use the standard `passwd` command because `/etc/shadow`
> is mounted read-only.

## 1. Connect to the printer

Open a terminal on your computer and replace `PRINTER_IP` with your printer's IP address.

```sh
ssh root@PRINTER_IP
```

Enter your current SSH password.

## 2. Change the SSH password

Copy and paste the entire block below into your SSH terminal.

```sh
(
  set -e
  umask 077

  cd /mnt/UDISK/.k2-unlocked/system/platform/private

  HASH=$(openssl passwd -6)

  if ! printf '%s\n' "$HASH" | grep -Eq '^[$]6[$][./A-Za-z0-9]{1,16}[$][./A-Za-z0-9]{86}$'; then
    echo "Invalid password hash. Password unchanged."
    exit 1
  fi

  cp -p root-password.sha512 root-password.sha512.bak

  TEMP=$(mktemp ./root-password.XXXXXX)
  trap 'rm -f "$TEMP"' EXIT

  printf '%s\n' "$HASH" > "$TEMP"
  chmod 600 "$TEMP"
  mv "$TEMP" root-password.sha512
  sync

  /usr/sbin/k2-network -ssh-only

  echo "Password updated successfully."
)
```

Enter your new password twice when prompted.

```text
Password:
Verifying - Password:
```

Characters will not appear on the screen as you type.

The previous password hash is automatically backed up before applying
the new password.

> [!IMPORTANT]
> Keep your current SSH session open until you have successfully
> verified the new password in a second SSH session.

## 3. Verify the new password

Open a **second terminal** on your computer without closing the original
SSH session.

Replace `PRINTER_IP` with your printer's IP address and run the following
command.

```sh
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password root@PRINTER_IP
```

Enter your **new password** when prompted.

This command forces password authentication, ensuring that an existing
SSH key does not bypass the password verification.

If you successfully log in, your new password is working.

> [!WARNING]
> If authentication fails, do not close your original SSH session or
> reboot the printer. Follow the recovery instructions below.

## 4. Remove the password backup

Once you have successfully logged in using your new password, remove
the previous password backup.

Run the following command from either SSH session.

```sh
rm -f /mnt/UDISK/.k2-unlocked/system/platform/private/root-password.sha512.bak
sync
```

You can now safely close both SSH sessions.

```sh
exit
```

Your new SSH password is active and will persist across reboots.

**No reboot is required.**

## Recovery — Restore the previous password

If you cannot log in using your new password, return to your original
SSH session and run the following commands.

```sh
(
  set -e
  cd /mnt/UDISK/.k2-unlocked/system/platform/private

  mv root-password.sha512.bak root-password.sha512
  chmod 600 root-password.sha512
  sync

  /usr/sbin/k2-network -ssh-only

  echo "Previous password restored successfully."
)
```

Open a second terminal and verify that you can log in using your
previous password before closing the original SSH session.