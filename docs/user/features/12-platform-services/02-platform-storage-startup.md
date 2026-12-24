# Shared storage and one-time startup

K2 Unlocked keeps shared G-code and time-lapse files on the printer’s user storage. At boot the data service can recreate required managed folders, check permissions, and restore links to those files. It cannot recover deleted contents or a damaged storage device.

A one-time boot request selects K2 Unlocked for a trial while retaining the saved default. After the system verifies startup, cleanup clears the temporary request. When switching slots, remember that the two installations may still share files. [Switch firmware](../../../user-guide/switch-firmware.md) covers the supported choices.
