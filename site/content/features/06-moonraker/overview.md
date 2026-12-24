# Moonraker

When you upload several G-code files, one finished metadata request should not hold up the rest. K2 Unlocked removes completed requests from the queue once the cached result is valid. That's the change behind [faster queue handling](01-moonraker-file-queue.md), not a promise that every thumbnail appears instantly.

The first public beta builds on [Moonraker v0.11.0 plus four upstream commits](https://github.com/Arksine/moonraker/commit/b559b9a81161f958a43c2f527b6ad96f73310d5d). It also connects [Fluidd](../07-fluidd/overview.md) and [Mainsail](../08-mainsail/overview.md) to the K2's [shared storage, recordings, and approved services](02-moonraker-files-services.md).
