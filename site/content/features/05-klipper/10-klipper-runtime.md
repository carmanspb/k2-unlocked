# K2 Klipper performance improvements

A curved surface can take thousands of short moves to print. K2 Klipper reduces the work the printer’s CPU does for each move while keeping the speeds and positions set by the slicer.

- **G-code** — Klipper reads the next part of the file in the background and processes common movement commands faster.
- **Pressure advance** — Klipper reuses calculations across neighbouring moves as it adjusts extrusion during acceleration and deceleration.
- **Bed mesh** — Klipper applies height corrections to short moves without splitting them into smaller segments unnecessarily.

[Compare CPU and memory use with stock Creality firmware](../02-performance-comparisons/01-performance.md). The measurements cover the entire printer software stack.
