# How K2 homing works

The selected K2 Plus and K2 Pro profiles check motor readiness before moving. When both horizontal axes need a reference, the printer homes **Y before X**. An X-only request can first home Y if its position is unknown. An XY-only home skips nozzle cleaning.

## K2 Plus and K2 Pro

| Model | When Z is unknown |
| --- | --- |
| K2 Plus | The paired Z motors prepare at their two bottom switches while the requested XY axes home. |
| K2 Pro | The single Z drive prepares at its bottom switch while the requested XY axes home. |

Once the bed is down and the preparation completes, the head cleans the nozzle in the rear service area and stays there for the monitored bed rise. If enabled and available, Print Watch checks for debris during that rise. The head then moves to the model’s probe position, the nozzle touches the bed to establish precise Z, and the bed backs away to clearance.

When Z is already known, the selected sequence uses the saved position for safe travel, cleans the nozzle, stages the approach and runs the final contact home without repeating bottom preparation. K2 Plus paired-Z tilt correction is a separate step in the print workflow.

## If homing stops

Read the touchscreen or Klipper error. A debris alert requires clearing the bed before tapping **Retry homing**. An interrupted home can invalidate the affected position. Wait for cleanup and follow the reported fault before issuing another motion request. Keep clear of the chamber throughout homing.

[What a bed-debris alert looks like](../08-print-watch/01-print-watch-bed-debris.md) · [K2 model profiles](../11-config/01-config-model-profiles.md)
