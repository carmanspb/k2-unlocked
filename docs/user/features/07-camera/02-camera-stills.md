# Stills for Print Watch and recording frames

The same chamber camera supplies live video, JPEG stills, Print Watch frames, and compressed recording keyframes. It opens on demand and can close when none of those features needs it.

For Print Watch, the selected configuration uses hardware decoding to get a fresh frame and scales the full chamber view to 640 × 360. The JPEG path can fall back to software if hardware decoding is unavailable. A JPEG or recording request does not consume a live viewer slot, and a working JPEG by itself does not establish that the direct Print Watch path is healthy.
