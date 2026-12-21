# Respond to a Print Watch alert

Use this walkthrough when a supported camera check is enabled under **Settings → Features → Print Watch**. Keep the chamber light on so you can inspect what the camera sees.

## The printer detects something on the bed

If the screen reports debris during homing, inspect the bed after motion stops. Clear the plate and tap **Retry homing** when it is safe. If you repeatedly see an alert on a clear bed, check the camera view, lighting, and plate surface before trying again.

![Bed debris alert with Retry homing button](../images/touchscreen/bed-debris-latest.png)

*Touchscreen demo capture. Retry only after checking that the plate is clear.*

## The printer pauses for a suspected print failure

Inspect the chamber and identify the affected part yourself. **Continue print** only if it is safe to do so. Cancel if the job cannot continue safely. If the file provides separate object data and the interface offers the choice, exclude the affected object and check that the remaining objects continue.

![Print attention prompt with an option to continue, cancel, or exclude an object](../images/touchscreen/failed-print-latest.png)

*Touchscreen demo capture. The alert asks you to decide what to do. The model does not identify the failed object.*

After selecting an action, check the job status. A finished resume or exclusion outcome from the same demonstration print still needs a capture.

[Detection settings and limits](../features/08-print-watch/overview.md) · [All guides](overview.md)
