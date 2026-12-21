# Chamber camera

Check the first layer from a browser while **Print Watch** uses the same camera on the printer. K2 Unlocked shares one chamber-camera pipeline between [live WebRTC viewing](01-camera-live.md), [JPEG stills](02-camera-stills.md), Print Watch, and [time-lapse recording](../09-timelapse/overview.md). Live views reuse the camera's video stream rather than re-encoding it for each viewer.

You can watch locally in [Fluidd](../05-fluidd/overview.md) or [Mainsail](../06-mainsail/overview.md) without a Creality account. For the view in supported Creality clients, see [Creality Bridge](../10-creality-bridge/overview.md).

The packaged defaults are 1080p on the K2 Plus and 720p on the K2 Pro, both at 15 frames per second. Stills, Print Watch frames, and recording keyframes do not occupy a live viewing slot.
