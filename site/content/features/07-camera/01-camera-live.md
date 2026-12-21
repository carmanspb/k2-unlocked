# Watch the chamber live

Open the camera card in Fluidd or Mainsail on the printer's network. Use the chamber light control if you want to check whether the first layer is going down cleanly. Local viewing does not require Creality Cloud.

| 1. Find the camera card | 2. Open a larger view |
| --- | --- |
| [![Fluidd dashboard showing the chamber camera and the expand control](../../images/feature-web/fluidd-camera-home.png)](../../images/feature-web/fluidd-camera-home.png) | [![Fluidd expanded chamber view with the chamber light button](../../images/feature-web/fluidd-camera-expanded.png)](../../images/feature-web/fluidd-camera-expanded.png) |

*Fluidd screenshots replay a recorded K2 chamber frame on a demo connection. They show the dashboard controls, not a live WebRTC test.*

WebRTC uses the original H.264 video. Optional RTSP over TCP taps the same stream. They share a default limit of three live viewers, so close an extra tab or player if a fourth view won't open. The camera stops after its last viewer or local feature releases it.

[Open the K2 web dashboards](../01-touchscreen/32-touchscreen-fluidd-and-mainsail.md) · [How stills and recordings can run alongside live viewing](02-camera-stills.md)
