# Update K2 Unlocked

Read the release notes before updating. They identify the printer models, starting versions, and update method for that release.

| What changes | Update path |
| --- | --- |
| Touchscreen or another compatible app or service | Signed K2 Unlocked APK packages for the installed Platform generation, when the release provides an approved package update. |
| Kernel, boot compatibility, or a new major Platform generation | Complete K2 Unlocked firmware image. Run Compatibility Check when required by the release and follow the installation instructions. |

## Package updates

On builds with the updater, open **Settings → System → Software updates** on the touchscreen. Tap the refresh icon to check. Open **Package updates → Review changes** and check the package plan before choosing **Update**. Keep the printer idle. Reconnect and verify the result if the touchscreen or a service restarts.

**Update packages automatically** applies to packages only. K2 System uses the signed feed configured for your installed Platform generation, resolves required dependencies, and leaves unrelated Alpine packages alone. The touchscreen uses K2 System’s maintenance and idle checks. Use the supported update control so those checks run.

## Check from SSH

If you already have [SSH access](11-ssh.md) on the selected beta, you can ask K2 System to check the printer’s own configured feed. Run this in the printer’s shell. It refreshes and displays the package plan without asking K2 System to install it.

```sh
python3 - <<'PYTHON'
import json
import socket

with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
    connection.settimeout(60)
    connection.connect("/run/k2-unlocked/system.sock")
    connection.sendall(b'{"version":1,"method":"packages.check"}\n')
    with connection.makefile("rb") as response:
        reply = json.loads(response.readline())
if "error" in reply:
    raise SystemExit(reply["error"].get("message", "Package check failed"))
print(json.dumps(reply["result"], indent=2))
PYTHON
```

Use **Software updates → Review changes** to install a compatible offer. The raw APK CLI does not perform the same reviewed-plan, maintenance, and recovery checks. The SSH example sends the same versioned check request used by K2 System clients. It is a package check only. For a full firmware offer, check the touchscreen.

## Full firmware upgrades

If **Firmware update available** appears, read the offer and the release notes before selecting **Update firmware**. Clear filament from the printhead when prompted and keep the printer idle. The updater backs up printer and service settings before replacing the K2 slot. A healthy trial boot restores the original default firmware selection. The new image starts with fresh settings and replaces extra software installed in the old slot. See [Keep settings and files](10-storage.md) and the [installation guide](../get-k2-unlocked/02-install.md).

These controls are documented on current development sources. Use the instructions for your installed release if a control is missing.

[How the signed package feed works](../features/13-package-feed/overview.md) · [Owner guides](overview.md) · [First-run recovery](../faq/first-run-recovery.md)
