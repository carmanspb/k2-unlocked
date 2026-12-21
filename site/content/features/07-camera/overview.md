# Chamber camera

Open Fluidd or Mainsail on the same network as the printer and use its camera view. The camera also serves supported Creality clients through [Bridge](../10-creality-bridge/02-bridge.md). Local browser viewing does not require Creality Cloud.

## What the selected beta provides

The camera starts when a viewer or local feature needs it and closes after demand ends. The packaged live defaults are 1080p on K2 Plus and 720p on K2 Pro at 15 frames per second. The video path uses WebRTC, with RTSP available where configured. The default shared limit is three live sessions. Local still captures and recording keyframes do not count as live viewing sessions.

## If the picture is missing

Check whether the printer is reachable and open the camera in just one dashboard to rule out the viewing limit. Turn on the chamber light to check the scene. If the local feed works but Creality’s app does not, check the [Bridge mode](../10-creality-bridge/02-bridge.md) separately. A live picture does not establish that Print Watch is enabled.

[Print Watch](../08-print-watch/overview.md) · [Time-lapse](../09-timelapse/overview.md)
