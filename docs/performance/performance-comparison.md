# Performance comparison


![K2 Unlocked 4.0.0-beta.1 measurements on K2 Plus for idle, camera streaming, homing, print startup, and active print](k2-unlocked-performance.png)

![Stock Creality 1.1.8.0 measurements on K2 Plus for idle, Creality Print camera streaming, homing, print startup, and active print](stock-creality-performance.png)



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

A separate computer reads  CPU, memory, and load counters over one SSH connection and does the timing and calculations. The measurement itself uses two passes.

1. **Whole-printer pass.** Read the aggregate CPU counters, available RAM, and system load once per second. Use the start and end CPU counters for the stage average. Use the highest valid one-second interval for the CPU peak. The capture records when each read happens so delayed reads can be identified.
2. **Service pass.** Repeat the same stage with a process snapshot every ten seconds and at the stage boundaries. Use each service's accumulated CPU time to calculate its average, and group related processes by their documented roles. This pass goes in a separate capture so the process scan stays out of the whole-printer peak readings.

## How to read the comparison

| Label | What it means |
| --- | --- |
| Total measured userspace | The combined CPU and resident memory (RSS) of the listed services. CPU is a percentage of both cores. Shared memory can appear in more than one service’s RSS. |
| Whole-printer CPU (both cores) | Average share of the K2 Plus's two CPU cores that was busy during the stage. |
| Available RAM range | Lowest and highest amount of RAM Linux reported available during the capture. |
| Peak CPU over one second | Highest CPU usage observed over a one-second interval across both cores. |
| Peak one-minute system load | Highest Linux one-minute load average observed during the stage. Fluidd shows this as **System Load**. It includes runnable tasks and tasks in certain kernel waits, and can exceed the core count. |
| Service CPU and RSS | Average CPU as a percentage of both cores, followed by resident memory in MiB and its percentage of total RAM. The table identifies whether RSS is an end-of-capture reading or a sampled peak. Shared pages can appear in several service rows. |

The sampler takes around 4-5% of CPU, even when the calculations run elsewhere. An asterisk on a peak means the published value excludes this overhead. The separately reported sampler CPU is a lower bound because other work, such as kernel activity, can be hard to attribute. A stage-wide overhead average cannot tell us what the sampler used in the exact second of the peak.
