# K2 Unlocked vs. stock Creality

K2 Unlocked recorded lower average CPU use across all five stages. It averaged **8.11% at idle** and **31.32% during active printing**, compared with **41.89%** and **62.11%** on stock Creality. These CPU figures use both cores as 100%.
The highest one-minute system load was **45% lower at idle** (0.62 vs. 1.12) and **89% lower during active printing** (0.47 vs. 4.30).

During active printing, the Print Watch model runner used slightly more CPU than Klipper (9.80% vs. 9.67%). Klipper had the highest sampled resident memory use at 50.45 MiB, followed by the model runner at 42.03 MiB. Whole-printer CPU also includes kernel and driver work for hardware-accelerated camera processing.
Print Watch uses a model with about 41% more parameters than Creality’s spaghetti detector. Its timed checks run every 5 seconds by default, compared with the 25-second interval reported in the stock firmware teardown.

## Test scope

These are recorded measurements on one K2 Plus running K2 Unlocked 4.2.0-beta.1 and stock Creality 1.1.8.0. They measure CPU, load, and memory during the workloads below. The comparison does not establish print-speed gains or results for K2 Pro or newer firmware.

<div class="k2-image-gallery" markdown="block">

[![K2 Unlocked measurements across five stages](../../images/performance/k2-unlocked-performance.png)](../../images/performance/k2-unlocked-performance.png)

[![Stock Creality measurements across five stages](../../images/performance/stock-creality-performance.png)](../../images/performance/stock-creality-performance.png)

</div>

*Click either image to enlarge it.*

## Average CPU across both cores

| Workload | K2 Unlocked | Stock Creality |
| --- | ---: | ---: |
| Idle | 8.11% | 41.89% |
| Camera streaming | 11.38% | 56.16% |
| Homing | 43.11% | 58.13% |
| Print startup | 18.12% | 55.39% |
| Active print | 31.32% | 62.11% |

Available memory during active printing ranged from 225.26 to 261.36 MiB on K2 Unlocked and 241.51 to 291.75 MiB on stock.

## Stages Measured

| Stage | What the printer is doing |
| --- | --- |
| Idle | No print or motion is active, the heaters have no targets, and the camera has no viewers. |
| Camera streaming | The printer is otherwise idle, with one camera viewer in Creality Print. |
| Homing | The printer runs the same homing operation on both firmware versions. The capture covers the motion through completion. |
| Print startup | The printer prepares the same print. This includes the heating, cleaning, homing, and leveling steps each firmware runs before the first layer. |
| Active print | The printer is actively printing. The comparison uses the same part of the same print where possible. |

A matched run uses the same printer, print file, and camera client.

## How numbers were collected

A separate computer reads CPU, memory, and load counters over one SSH connection and does the timing and calculations. The measurement itself uses two passes.

1. **Whole-printer pass.** Read the aggregate CPU counters, available RAM, and system load once per second. Use the start and end CPU counters for the stage average. Use the highest valid one-second interval for the CPU peak. The capture records when each read happens so delayed reads can be identified.
2. **Service pass.** Repeat the same stage with a process snapshot every ten seconds and at the stage boundaries. Use each service's accumulated CPU time to calculate its average, and group related processes by their documented roles. This pass goes in a separate capture so the process scan stays out of the whole-printer peak readings.

## How to read the comparison

| Label | What it means |
| --- | --- |
| Total measured userspace | The combined CPU and resident memory (RSS) of the listed services. CPU is a percentage of both cores. Shared memory can appear in more than one service’s RSS. |
| Whole-printer CPU (both cores) | Average share of the K2 Plus's two CPU cores that was busy during the stage. |
| Available RAM range | Lowest and highest amount of RAM Linux reported available during the capture. |
| Peak CPU over one second | Highest CPU usage observed over a one-second interval across both cores. |
| Highest one-minute system load | Highest Linux one-minute load average observed during the stage. Fluidd shows this as **System Load**. It includes runnable tasks and tasks in certain kernel waits, and can exceed the core count. |
| Service CPU and RSS | Average CPU as a percentage of both cores, followed by resident memory in MiB and its percentage of total RAM. The table identifies whether RSS is an end-of-capture reading or a sampled peak. Shared pages can appear in several service rows. |

[Compare touchscreen responsiveness](02-touchscreen-performance.md)
