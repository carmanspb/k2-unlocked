# How Klipper reduces host work

While printing from a file, Klipper reads upcoming G-code in the background. Common plain movement commands use a shorter parsing path, and pressure advance reuses calculations across its smoothing window. The bed-mesh calculation can correct short moves directly when they do not need to be split.

These changes reduce work in the host code. They do not change the motion targets you select in the slicer. The [whole-printer performance comparison](../../../performance/performance-comparison.md) covers complete firmware workloads and cannot isolate these specific changes.

When you exclude a printable object, Klipper also refreshes motion timing after skipped moves. Exclusion requires object definitions in the file.
