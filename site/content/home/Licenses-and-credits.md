# Licenses & Credits


K2 Unlocked is free and will never lock features behind a paywall.
Tt is distributed under [GNU General Public License, version 3](https://github.com/carmanspb/k2-unlocked/blob/main/LICENSE).
Each component retains its own license and copyright notices. See the [project’s license and notice index](https://github.com/carmanspb/k2-unlocked/blob/main/assets/licenses/LICENSES-AND-THIRD-PARTY-NOTICES.txt) for the files included in the license bundle.

| Component | License and notices |
| --- | --- |
| Linux kernel and matching modules | GPL-2.0-only. The Linux syscall exception applies where marked.<br>[Kernel licensing rules](https://docs.kernel.org/process/license-rules.html) · [K2 kernel build inputs](https://github.com/carmanspb/k2-unlocked-platform/tree/develop/kernel) |
| Alpine Linux base | Each package has its own terms. The [Alpine package lock](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/platform/rootfs/profiles/system/alpine.lock.json) records package versions, source locations, and declared licenses. FFmpeg's applicable terms depend on its build configuration. [FFmpeg licensing](https://ffmpeg.org/legal.html) |
| CPython and Python dependencies | CPython uses the Python Software Foundation License Version 2 and carries additional notices. Python dependencies retain their own terms. <br>[Platform Python input lock](https://github.com/carmanspb/k2-unlocked-platform/blob/develop/platform/rootfs/profiles/system/python-inputs.lock.json) |
| Klipper, Moonraker, Fluidd, and Mainsail | GNU GPL version 3 license files. <br>[Klipper](https://github.com/carmanspb/k2-unlocked-klipper/blob/master/COPYING) · [Moonraker](https://github.com/carmanspb/k2-unlocked-moonraker/blob/master/LICENSE) · [Fluidd](https://github.com/carmanspb/k2-unlocked-fluidd/blob/develop/LICENSE) · [Mainsail](https://github.com/carmanspb/k2-unlocked-mainsail/blob/develop/LICENSE) |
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
for filling gaps in my research and encouraging me to make the kernel and distribution work available to the community.
Some K2 integrations in K2 Unlocked’s Klipper build are based on Jacob’s Kalico work, including motor control, PRTouch, and CFS support. I used his implementations as a starting point because they were further along than my own at the time, then modified and extended them for K2 Unlocked.
