# SSH to the printer

## 1. Turn on SSH

During first-time setup, switch on **SSH** under **Choose your features**. It takes effect when you finish the wizard. If you skipped it, open **Settings → Features → SSH** and turn it on there.

![Features tab showing the SSH switch and its question-mark help button](../images/features/software.png)

Tap **?** next to **SSH** for the printer’s connection details. Keep the credential private. Find the printer’s IP address in **Settings → Network**.



![Network settings on the touchscreen](../images/features/network.png)

## 2. Connect from your computer

On the same network, open a terminal, replace `PRINTER_IP` with the address on the printer, and run:

```sh
ssh root@PRINTER_IP
```

Check the host-key fingerprint against a trusted copy before accepting it. If a known fingerprint changes unexpectedly, stop and check that you’re reaching the right printer. When prompted, enter the credential shown by the printer. Your terminal won’t show characters as you type the password.

Use `hostname` to check which machine you reached and `exit` to disconnect. Do not forward SSH from the internet. Turn SSH off again when you no longer need it.

If you need SSH **before** installing K2 Unlocked, use the stock firmware steps under [Before you begin](../get-k2-unlocked/01-kernel-compatibility.md#before-you-begin). The stock and K2 Unlocked logins can differ.

>[!TIP]
> Recomendation: [change default ssh password](../guides/07-change-ssh-password.md)