# Camera ownership and integration

Scope and sources: [K2 Plus 1.1.8.0 baseline, E2–E3](README.md), and the existing [OpenKlipper camera implementation, E5](README.md).

## Stock capture, local video, and cloud video

These are separate paths with different lifecycle and identity dependencies:

| Component | Source-established behavior |
| --- | --- |
| `/usr/bin/auto_uvc.sh` | Handles camera add/remove/reload/stop; starts capture and local transport |
| `cam_app` | Main camera capture; stock script requests 1920×1080 at 15 fps from `/dev/v4l/by-id/main-video*` |
| `cam_sub_app` | Secondary camera path when present; do not assume every model has one |
| `webrtc_local` | Started alongside main capture by `auto_uvc.sh`; local WebRTC path |
| `/etc/init.d/webrtc` → `webrtc` | Separate transport process started with factory serial and selected environment |

The stock-ready test observed main `cam_app` and `webrtc`. Source inspection establishes the `webrtc_local` launch path, but its playback was not tested in that experiment.

Stock cloud WebRTC startup rejects an empty/all-zero serial and derives its environment from `system_config.json` unless overridden. Stopping `/etc/init.d/webrtc` does not, by itself, release `cam_app` or remove the local path. Conversely, a healthy capture process does not prove cloud video works.

Stock nginx routes `/webcam/` through `/webcam4/` to local ports **8080–8083**. Those routes configure proxy destinations; they do not prove an MJPEG producer is listening there.

## Existing OpenKlipper replacement

[Hark Cam startup](https://github.com/carmanspb/K2-OpenKlipper/blob/7b69e0b3549fb7d6618f6e97256e639cb5726632/harkcam/start.sh) and [streamer](https://github.com/carmanspb/K2-OpenKlipper/blob/7b69e0b3549fb7d6618f6e97256e639cb5726632/harkcam/harkcam.py) provide two modes:

- **MJPEG:** stop competing vendor capture/local transport; one ffmpeg capture supplies shared frames, snapshots, and streams on 8080. Configuration includes resolution, total frame budget, and viewer limit.
- **Local WebRTC:** reuse `cam_app` and `webrtc_local`, with an adapter for Mainsail/Fluidd signaling. The implementation uses 720p and caps viewers; snapshots are unavailable in this mode.

Both modes disable the stock cloud `webrtc` service. The MJPEG path uses `/?action=stream` and `/?action=snapshot`; camera settings live in `printer_data_mainline/config/harkcam.cfg`. Source comments report device-release delays and USB video failures on rapid restarts. Treat those as existing implementation constraints to reproduce, not a newly measured performance result.

## K2 Unlocked requirements and next checks

Give one service ownership of camera capture. Prevent hotplug, monitor, and cloud services from silently starting competing producers. Make camera restarts independent of Klipper, and wait for device release before reopening capture.

Keep local camera availability independent of account support. Cloud video may require a compatibility adapter or shared encoded output; simultaneous Hark Cam and stock cloud operation has not been established. Do not enable both by assumption.

Validate cold boot, restart, unplug/replug, local snapshots, browser playback, multiple viewers, cloud on/off, and CPU/network load during printing. Confirm the actual device mapping and secondary-camera behavior per model. The stock test established process presence and a working printer backend, not end-to-end video or camera performance acceptance.
