# K2 Camera

K2 Camera is a custom video pipeline optimised for the [K2 Platform](../00-platform/overview.md). Live video, Print Watch, snapshots and time-lapse recording share a single capture from the chamber camera. To keep CPU and memory use low, the pipeline keeps frames compressed until a feature needs the actual image.

## One hardware-encoded stream for all WebRTC and RTSP viewers {#live-video}

The chamber camera encodes video in hardware at **1080p on the K2 Plus** and **720p on the K2 Pro**, both at **15 frames per second** by default. K2 Camera sends the same compressed frames to every viewer. Opening a second dashboard adds a network connection without starting another capture or video encoder.

[K2 Fluidd](../07-fluidd/03-fluidd-chamber-light.md) and [K2 Mainsail](../08-mainsail/03-mainsail-chamber-light.md) use WebRTC for local viewing. For Creality Print and Creality Cloud, [K2 Creality Bridge](../12-creality-bridge/overview.md) sets up the connection and K2 Camera delivers the video. K2 Camera also supports optional RTSP streaming.

<div class="k2-image-gallery" markdown="block">

[![Chamber camera on the K2 Fluidd dashboard](../../images/features/fluidd-camera-home.png)](../../images/features/fluidd-camera-home.png)
K2 Fluidd dashboard

[![Expanded camera view with the chamber light control](../../images/features/fluidd-camera-expanded.png)](../../images/features/fluidd-camera-expanded.png)
Expanded camera view

</div>

## Reserved live access for Creality Print and Creality Cloud {#dedicated-viewing-slots-for-creality-print-and-creality-cloud}

K2 Fluidd, K2 Mainsail and RTSP viewers share a pool of viewing slots. K2 Camera adds **one dedicated slot for Creality Print** and **one for Creality Cloud** while their respective K2 Creality Bridge modes are active.

Even when all shared slots are in use, each Creality client can still open its first live view. Additional views use an available shared slot. Print Watch, snapshots and time-lapse recording use no viewing slots.

## Fixed memory use for the frame cache on long prints {#frame-reuse-and-the-2-mib-h264-cache}

K2 Camera reads compressed frames through the [K2 kernel’s](../00-platform/02-platform-kernel.md) V4L2 interface. It maps the camera buffers into memory once per capture session and returns each buffer to the driver for reuse.

Most H.264 frames describe changes since earlier frames. To produce a fresh snapshot, the decoder needs a complete starting image, called a **keyframe**, and the changes that followed it. K2 Camera keeps that sequence in a shared **2 MiB cache**. Each new keyframe replaces the previous sequence, so the cache stays the same size throughout a long print.

## Hardware-accelerated Print Watch frames and snapshots {#shared-hardware-decoding-for-print-watch-and-snapshots}

A separate GStreamer process uses the Cedrus hardware decoder to turn compressed video into an image while live streaming continues. When [K2 Print Watch](../10-print-watch/overview.md) and a JPEG snapshot need the same frame, the pipeline decodes it **once**.

- **Print Watch** gets the full chamber view scaled to **640 × 360** in NV12 format. Analysis can start before the JPEG is ready.
- **Snapshots** use the full-resolution image. If hardware decoding is unavailable, JPEG snapshots can fall back to software decoding.

## Direct H.264 keyframes for time-lapse recording {#time-lapse-recording}

For each sample, [K2 Time-lapse](../11-timelapse/overview.md) requests a fresh H.264 keyframe. The recorder saves only the selected compressed frames. This leaves video encoding for the final MP4 until after the print finishes.

## On-demand capture frees the camera when idle {#on-demand-capture-and-idle-memory-use}

K2 Camera releases the camera as soon as the last request finishes and no live viewer remains. This lets the camera sit idle even between time-lapse samples.

The decoder stays ready for closely spaced requests, then exits after **10 seconds** of inactivity to release its memory.

## 44% lower camera CPU use and 14% lower peak memory use during printing {#cpu-and-memory-use-during-printing}

In the [K2 Plus comparison](../02-performance-comparisons/01-performance.md#test-scope), the camera processes averaged **44% less CPU** and used **14% less peak resident memory** during active printing.

| Camera processes | K2 Unlocked | Stock Creality |
| --- | ---: | ---: |
| Average CPU across both cores | 2.47% | 4.40% |
| Peak sampled resident memory | 28.27 MiB | 33.00 MiB |

These figures cover the camera processes. The whole-printer measurements also include kernel and driver work.
