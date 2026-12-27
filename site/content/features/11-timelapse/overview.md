# K2 Time-lapse

K2 Time-lapse records a print without parking the toolhead or adding camera moves to the G-code. The recorder uses layer and progress updates from [K2 Moonraker](../06-moonraker/overview.md) to decide when to capture a frame from [K2 Camera](../09-camera/overview.md#time-lapse-recording).

## Direct H.264 capture without re-encoding during printing

For each shot, K2 Camera supplies a fresh keyframe, a complete image already compressed by the camera’s hardware. The recorder saves it directly, skipping JPEG conversion and video encoding during capture. Live viewing and Print Watch can continue on the same camera stream.

## Layer-by-layer recording with extra frames on long layers

The recorder requests a frame at the start of each layer. On long layers, it can take additional shots at least **30 seconds** apart by default. A new layer takes priority over a pending extra shot.

Until the printer reports a layer change, K2 Time-lapse uses elapsed print time to schedule shots. If the slicer provides no time estimate, it spaces them by G-code file progress instead.

## Adaptive storage use for long prints

K2 Time-lapse uses the expected layer count, print duration and available space to plan the recording. It reserves space for layer starts first and spreads extra shots across the print. If frames take more space than expected, the recorder takes fewer extra shots.

The default limit is **256 MiB** of compressed frames per print. The recorder lowers that limit when space is tight to leave room for the final MP4. If the space runs out, it keeps the frames already saved.

## Pause, resume and partial recordings

Recording pauses with the print and resumes in the same clip. After a cancellation or print error, K2 Time-lapse can still produce a partial video from the saved frames. By default, a recording needs at least **five minutes of active printing** to appear in the library. Paused time doesn’t count.

## Background MP4 rendering and mobile playback

After printing, a low-priority worker processes one recording at a time. A new print can start while the previous clip finishes rendering.

For 720p and 1080p recordings, FFmpeg adds a one-second K2 Unlocked opening by default and encodes the video at **15 frames per second** unless configured otherwise. Playback can start before the download finishes. The last captured frame becomes the cover image.

To skip the opening and copy the video without re-encoding, set `add_opening = false` under `[timelapse]` in `printer_data/config/k2-unlocked-services/timelapse.cfg`. Set `add_opening = true` or omit the setting to keep the opening. Restart `k2-timelapse` while idle or reboot the printer to apply changes.

## Recording export from all five interfaces {#recording-library}

[K2 Fluidd](../07-fluidd/04-fluidd-timelapse.md) and [K2 Mainsail](../08-mainsail/04-mainsail-timelapse.md) support direct MP4 downloads. [K2 Creality Bridge](../12-creality-bridge/overview.md#live-camera-viewing-and-time-lapse-export) makes the same recordings available for viewing and export in **Creality Print** and **Creality Cloud**.

On the touchscreen, [Files → Timelapses](../03-touchscreen/02-touchscreen-timelapses.md) lists the recordings and lets you copy individual clips to a [USB drive](../03-touchscreen/26-touchscreen-storage.md).

<div class="k2-image-gallery" markdown="block">

[![Time-lapse switch in General settings](../../images/features/general.png)](../../images/features/general.png)
Time-lapse settings

[![Recorded clips with USB export controls](../../images/features/recordings.png)](../../images/features/recordings.png)
Recording library

</div>
