# How Klipper reduces host work

The K2 host reads G-code while the printer moves. This build reads ahead in the background, parses plain movement commands through a shorter path, and reuses pressure-advance calculations across their smoothing window. Short moves can also get a bed-mesh correction without being split unnecessarily. Your slicer's motion targets don't change.

When you [exclude an object](../01-touchscreen/22-touchscreen-skip-print-objects.md), the host refreshes motion timing after the skipped commands. Exclusion requires object definitions in the file.

The [whole-printer performance comparison](../../performance/performance-comparison.md) measures complete firmware workloads. It doesn't give a percentage for Klipper or any one of these changes.
