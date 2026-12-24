# Share the camera with stills, Print Watch, and recordings

You can leave the live view open while the printer checks a frame or records a time-lapse. All four uses share the same chamber camera, but they're not four live streams.

| What uses the camera | What it needs |
| --- | --- |
| [Live view](01-camera-live.md) | The original video stream, shared by WebRTC and optional RTSP viewers. |
| JPEG stills | A fresh decoded frame; the still-image path can use software when hardware decode is unavailable. |
| [Print Watch](../10-print-watch/overview.md) | A hardware-decoded frame scaled to 640 × 360, keeping the full chamber in view. |
| [Time-lapse](../11-timelapse/overview.md) | Compressed video keyframes that the recorder can collect without parking the toolhead. |

A JPEG working in the browser does not by itself confirm that Print Watch's direct frame path or a live video session is working.
