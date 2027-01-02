<p align="center">
  <img src="assets/banner.png" alt="Project Banner" width="830" />
  </p>
<p align="center">
 <a href="https://github.com/carmanspb/k2-unlocked/releases/latest">
  <img alt="K2 Unlocked " src="https://img.shields.io/github/v/release/carmanspb/k2-unlocked?filter=%21%2A-%2A&amp;label=Stable&amp;color=238636">
</a>
&ensp;
 <!--<a href="https://github.com/carmanspb/k2-unlocked/releases">
  <img alt="K2 Unlocked" src="https://img.shields.io/github/v/release/carmanspb/k2-unlocked?include_prereleases&amp;filter=%2A-beta%2A&amp;sort=semver&amp;label=Beta&amp;color=8250DF">
</a>
&nbsp;&nbsp;-->
<a href="LICENSE">
  <img alt="License: GPL-3.0" src="https://img.shields.io/badge/License-GPL--3.0-0969DA?style=flat">
</a>
&nbsp;&nbsp;
  <a href="https://github.com/sponsors/carmanspb">
    <img alt="Sponsor Me!" src="https://img.shields.io/badge/Sponsor%20Me!-white?style=social&amp;logo=github">
  </a>
  &nbsp;&nbsp;
<a href="https://ko-fi.com/k2unlocked">
  <img alt="Support K2 Unlocked on Ko-fi" src="https://img.shields.io/badge/Ko--fi-white?logo=kofi&amp;logoColor=F16061&amp;style=social">
</a>
</p>



<h4 align="center">
  <a href="https://k2unlocked.org/install.html"><strong>Get K2 Unlocked</strong></a> &middot;
  <a href="https://k2unlocked.org/features/index.html">Features</a> &middot;
  <a href="https://k2unlocked.org/features/performance-comparisons/index.html">Performance</a> &middot;
  <a href="https://k2unlocked.org/want-to-help.html">Contributing</a>
</h4>

<br>

K2 Unlocked is free modern alternative firmware for the Creality K2 series printers. It combines a custom Linux system, K2-specific optimizations, open-source printing tools and much more in one firmware image. All tuned for efficiency.


## K2 Unlocked is based on 

+ **K2 Unlocked** |  Assembly,Release cycle and artifacts, custom apk repository.
+ [**K2 Platform**](https://github.com/carmanspb/k2-unlocked-platform/tree/develop) | Custom **Alpine Linux 3.24.4** with latest LTS Linux **6.18.66 LTS** kernel built specifically for K2 Plus and K2 Pro,includes all needed drivers, configurations. Plus kernel compatibility test and much more
+ [**K2 Platform Services**](https://github.com/carmanspb/k2-unlocked-platform-services) | K2-specific startup, storage, network, and system services. 
+ [**K2 Klipper**](https://github.com/carmanspb/k2-unlocked-klipper) | Mainline Klipper with K2-specific homing, probing,Cartographer 3D  and Creality Filament System (CFS) support,CFS API, bed obstacle detect,belt tensioning, bed soak, chamber-assisted warmup and more
+ [**K2 Hardware Bus**](https://github.com/carmanspb/k2-unlocked-hardware-bus) | Native RS-485 service for K2 motor controllers, CFS, and RFID communication, with priority scheduling, scoped fault recovery, and a thin Klipper client.
+ [**K2 Moonraker**](https://github.com/carmanspb/k2-unlocked-moonraker) | Mainline Moonraker with memory and performance optimizations
+ [**K2 Fluidd**](https://github.com/carmanspb/k2-unlocked-fluidd) and [**K2 Mainsail**](https://github.com/carmanspb/k2-unlocked-mainsail) | Two browser interfaces based on upstream Fluidd and Mainsail, each with CFS controls and K2-specific defaults running together with selection which to run on port 80
+ [**K2 Native Touchscreen**](https://github.com/carmanspb/k2-unlocked-touchscreen) | A fast, low CPU and Memory touchscreen interface built for K2 Unlocked. Temperatures, Axes, CFS, Meshing, printer features, interactive bed screw adjustment, settings for  services and hardware and more
+ [**K2 Creality Bridge**](https://github.com/carmanspb/k2-unlocked-creality-bridge) | Optional printer control through Creality Print on your local network or Creality Cloud remotely.
+ [**K2 Camera**](https://github.com/carmanspb/k2-unlocked-camera) | Low ram and CPU optimized camera service
+ [**K2 Config**](https://github.com/carmanspb/k2-unlocked-config) | Model-specific Klipper profiles, print macros, and application defaults. |
+ [**K2 Print Watch**](https://github.com/carmanspb/k2-unlocked-print-watch) Bed debris and failed print detection right on the K2

## Help improve K2 Unlocked

See [Want to help?](https://k2unlocked.org/want-to-help.html) for ways to contribute ([Markdown source](site/content/home/Want-to-help.md)).

- **[Share a failed-print timelapse](https://k2unlocked.org/want-to-help.html#share-print-watch-examples).** If you caught a print going wrong on camera, share the clip in a GitHub issue. Include your printer model and a sentence about what went wrong. It can help improve Print Watch.
- **[Test on a K2 or K2 Pro](https://k2unlocked.org/want-to-help.html#help-test-k2-printers).** Most testing so far has been on the K2 Plus. If you’d like to help test beta builds on either model, open an issue and tell me which printer you have.
- **Contribute a fix or improve the docs.** See the [contributing guide](CONTRIBUTING.md) for how to get started.

## Licenses and third-party notices

This repository includes the [GNU General Public License, version 3](LICENSE).
Each component retains its own license and copyright notices.

| Component | License and notices |
| --- | --- |
| Linux kernel and matching modules | GPL-2.0-only. The Linux syscall exception applies where marked.<br>[Kernel licensing rules](https://docs.kernel.org/process/license-rules.html) · [K2 kernel build inputs](https://github.com/carmanspb/k2-unlocked-platform/tree/develop/kernel) |
| Alpine Linux base | Each package has its own terms. The [Alpine package lock](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/platform/rootfs/profiles/system/alpine.lock.json) records package versions, source locations, and declared licenses. FFmpeg's applicable terms depend on its build configuration. [FFmpeg licensing](https://ffmpeg.org/legal.html) |
| CPython and Python dependencies | CPython uses the Python Software Foundation License Version 2 and carries additional notices. Python dependencies retain their own terms. <br>[Platform Python input lock](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/platform/rootfs/profiles/system/python-inputs.lock.json) |
| Klipper, Moonraker, Fluidd, and Mainsail | GNU GPL version 3 license files. <br>[Klipper](https://github.com/carmanspb/k2-unlocked-klipper/blob/master/COPYING) · [Moonraker](https://github.com/carmanspb/k2-unlocked-moonraker/blob/master/LICENSE) · [Fluidd](https://github.com/carmanspb/k2-unlocked-fluidd/blob/develop/LICENSE) · [Mainsail](https://github.com/carmanspb/k2-unlocked-mainsail/blob/develop/LICENSE) |
| K2 Hardware Bus | GNU GPL version 3. [Hardware Bus license](https://github.com/carmanspb/k2-unlocked-hardware-bus/blob/main/LICENSE) |
| Cartographer integration | [Bundled Cartographer GPL version 3 license](https://github.com/carmanspb/k2-unlocked-klipper/blob/master/lib/cartographer/LICENSE) |
| Native touchscreen | GNU GPL version 3. LVGL, cJSON, fonts, and icons retain their own terms. <br>[Touchscreen license](https://github.com/carmanspb/k2-unlocked-touchscreen/blob/main/LICENSE) · [Packaged third-party notices](https://github.com/carmanspb/k2-unlocked-touchscreen/tree/main/precompiled/armv7/licenses) |
| Camera service | GPLv3 for Camera releases after the license change. Earlier MIT releases ship with their original notice. Compiled dependencies retain their own terms, including MPL 2.0 for libjuice. The snapshot helpers use system FFmpeg, libjpeg-turbo, and GStreamer libraries, whose notices depend on the shipped builds. <br>[Camera third-party notices](https://github.com/carmanspb/k2-unlocked-camera/blob/develop/THIRD_PARTY_NOTICES.md) |
| Print Watch runner | GPL-3.0 for project code. The firmware license bundle includes ncnn, libjpeg-turbo, and the linked IJG notice for the native runner. |
| Print Watch bed-debris model | Model weights: CC BY-NC-SA 4.0 for noncommercial use; commercial use requires a separate paid written license. Credit carman-spb / K2 Unlocked, link to the model source and license, and indicate changes when sharing the model. Include the full license at `/usr/share/licenses/k2-print-watch-model-bed-debris/LICENSE`. Training code: GPL-3.0. The separately published K2 Plus bed-debris dataset is CC BY-SA 4.0. <br>[Model license](https://github.com/carmanspb/k2-unlocked-print-watch/blob/main/models/bed_debris/LICENSE) · [Source code license](https://github.com/carmanspb/k2-unlocked-print-watch/blob/main/LICENSE) · [Dataset](https://huggingface.co/datasets/carman-spb/k2-plus-bed-debris) |
| Failed-print detection model | Based on Oliver Bravery's PrintGuard Light-derived weights under AGPL 3.0. The timm starting checkpoint is Apache-2.0. <br>[Model license](https://github.com/carmanspb/k2-unlocked-print-watch/blob/develop/models/failed_print/mobilenetv4-640x360/licenses/LICENSE.md), [AGPL text](https://github.com/carmanspb/k2-unlocked-print-watch/blob/develop/models/failed_print/mobilenetv4-640x360/licenses/AGPL-3.0.txt), and [third-party notices](https://github.com/carmanspb/k2-unlocked-print-watch/blob/develop/models/failed_print/mobilenetv4-640x360/licenses/THIRD_PARTY_NOTICES.md) |

If you redistribute a firmware build, include the license texts and notices
for the versions it contains and provide corresponding source where the
applicable licenses require it.

## Acknowledgments

Thanks to [Jacob10383](https://github.com/Jacob10383/k2-plus-custom-firmware)
for filling some of gaps in my own research and  inspiring me to finally do full cycle kernel and distributive work to make what was used only by me available to the community.
Some K2 integrations in K2 Unlocked’s Klipper build are based on Jacob’s Kalico work, including motor control, PRTouch, and CFS support. I used his implementations as a starting point because they were further along than my own at the time, then modified and extended them for K2 Unlocked.

## Affiliation, risk, and warranty
K2 Unlocked  is an independent open-source project for Creality K2 printers.
Creality has no affiliation with K2 Unlocked and does not endorse it.
K2 Unlocked does not bundle proprietary Creality code, scripts, or binaries.
The printer's controllers and MCUs continue to run the Creality firmware already installed on them.

Installing or running K2 Unlocked software or the kernel compatibility check can damage the printer, cause data loss, or incur recovery costs.
The compatibility check presents these risks and asks you to acknowledge them before staging the test.

To the extent permitted by applicable law, K2 Unlocked provides all source code, binaries, images, tools, documentation, and other materials from
its repositories “as is” without warranty. To the same extent, the project's authors, contributors, and distributors are not liable for loss or damage
arising from use of those materials and have no obligation to provide support, recovery, repairs, replacement hardware, or compensation, unless they 
separately agree in writing or applicable law requires it. Reporting a problem does not create such an obligation.


## AI usage

K2 Unlocked Projects are built using my [custom AI software factory framework](https://k2unlocked.org/development.html#ai-software-development-factory).
It uses multiple local and mainstream AI models and covers all software lifecycle.
Development is spec based, research, profiling, architecture decisions and design fully done by me. 
All PRs are human reviewed.
