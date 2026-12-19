# Camera and timelapse settings

To record a print with the default settings, turn on **Timelapse** on the
touchscreen before you start printing. Recording is off by default. The
printer remembers your choice after a reboot.

## Find the settings

In Fluidd or Mainsail, open the configuration file browser and select
`k2-unlocked-services/`. Over SSH, the same folder is at
`/mnt/UDISK/.k2-unlocked/printer_data/config/k2-unlocked-services/`.

| To change | Edit | Restart after saving |
| --- | --- | --- |
| Live camera resolution, frame rate or viewer limit | `camera.cfg` | `k2-camera` |
| How often to capture frames and how fast the video plays | `timelapse.cfg` | `k2-timelapse` |

Wait until the printer is idle and any previous video has finished saving.
Keep a copy of the file before editing. Save your changes and restart the
listed service or reboot the printer. Neither file belongs in a Klipper
`[include]` directive.

These instructions apply to K2 Plus and K2 Pro firmware with the CFG camera
service. If you previously customized `camera.json`, enter the values you
want in `camera.cfg`. The printer ignores the old file. Renaming it leaves
the contents in JSON format, which the camera cannot read.

## Adjust the live camera

The printer selects a profile for your model. Both profiles use 15 frames
per second and allow up to three viewers. K2 Plus uses 1920 × 1080 and
K2 Pro uses 1280 × 720.

For example, to limit the camera to two viewers, change the existing
`max_viewers` line under `[camera]` to `max_viewers = 2`. Keep the other
lines in place. Use each key once, leave values unquoted and keep
`rtsp_listen =` empty to leave RTSP disabled.

If the preview fails after an edit, restore your saved copy and restart
the camera. Check for duplicate keys and confirm that the camera supports
the requested resolution and frame rate.

## Adjust the recording

The camera's `fps` controls the live stream. The recorder's `output_fps`
controls MP4 playback and also affects how many frames the recorder aims
to save. To change clip length while keeping playback at 15 FPS, adjust
the factor for the relevant print size.

These are the default contents of `timelapse.cfg` with comments omitted.

```ini
[timelapse]
output_fps = 15
minimum_duration = 2
short_print_threshold = 150
medium_print_threshold = 900
short_print_factor = 2
medium_print_factor = 4
long_print_factor = 12
```

| Layers | Factor | Target duration |
| --- | --- | --- |
| 1–150 | `short_print_factor` | 5 seconds |
| 151–900 | `medium_print_factor` | 9 seconds |
| 901 or more | `long_print_factor` | 25 seconds |

The target in seconds is `minimum_duration × factor + 1`. For example,
changing `medium_print_factor` from 4 to 6 raises the target for a
500-layer print from 9 to 13 seconds. The recorder selects evenly spaced
layers. Rounding and missed captures can shorten the result. If the file
provides no layer count, the recorder uses print progress and the short
print target.

Use whole numbers from 1 to 60 for playback FPS, duration and factors.
Layer thresholds range from 1 to 1,000,000. Keep the short threshold
below the medium threshold. If the file is invalid, the recorder logs a
warning and uses defaults until you correct the file and restart it.

## Find the finished video

During printing the recorder saves selected compressed frames. Once the
print completes, it creates the MP4 and removes the temporary files after
success. Starting the next print lets the previous video finish saving.
If a print stops or fails after the recorder has saved frames, it creates
a partial MP4. Empty captures are discarded.

At 720p and 1080p, a one-second opening card adds to the capture durations
shown above. The recorder uses the last captured frame for the video preview.

Moonraker serves completed videos from the timelapse library. Over SSH,
look in `/mnt/UDISK/printer_data/timelapse/`.

If you customized an older setup, remove the old Moonraker `[timelapse]`
section, Klipper `[include timelapse.cfg]` and slicer capture commands.
Keep the new `k2-unlocked-services/timelapse.cfg` file.
