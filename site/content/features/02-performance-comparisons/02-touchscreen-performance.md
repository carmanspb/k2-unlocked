# Screen performance

During printing, the first on-screen change after an automated tap took **0.18 seconds** on K2 Unlocked and **0.30 seconds** on stock Creality. At idle, the times were **0.19 seconds** and **0.28 seconds**. These are median response times.

The test used a K2 Plus with one CFS.
CPU figures cover the touchscreen and its backend, with both CPU cores counting as 100%.
Tap response was measured from the start of an automated navigation tap to the first visible change in the framebuffer, which was checked roughly every 20 ms. The measurements exclude delays from the physical touch sensor and LCD scan-out.


[![Touchscreen measurements, stock Creality compared with K2 Unlocked. At idle, average CPU without taps and while navigating was 14.20% / 17.75% vs. 3.70% / 11.20%. Median and maximum tap response was 0.28 / 0.40 s vs. 0.19 / 0.24 s. During printing, CPU was 9.80% / 21.75% vs. 4.75% / 9.10%, and tap response was 0.30 / 0.44 s vs. 0.18 / 0.20 s.](../../images/features/touchscreen-performance.png)](../../images/features/touchscreen-performance.png)

For full-printer CPU and memory measurements, see the [system performance comparison](01-performance.md).
