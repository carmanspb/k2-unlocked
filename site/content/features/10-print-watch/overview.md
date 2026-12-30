# K2 Print Watch

K2 Print Watch runs on the printer. It checks the bed for leftover parts during homing, watches for failed prints and monitors filament movement through the CFS. The service manages two camera models, loads only the one needed for the current stage and schedules checks around bed movement and layer changes.

## Bed debris detection trained on K2 Plus camera footage {#bed-debris}

The MobileNetV3 Small model was trained on [K2 Plus chamber images](https://huggingface.co/datasets/carman-spb/k2-plus-bed-debris) of clear and obstructed build plates. Training included worn CryoGrip plates to reduce false alarms.

As the bed rises during [initial homing](../05-klipper/01-klipper-homing.md), Print Watch requests a fresh frame as soon as it finishes analysing the previous one. Two consecutive detections trigger a request to K2 Klipper to stop the rise before nozzle contact.

## Failed print detection that adapts to layer time {#failed-print}

Print Watch checks the full chamber view at each layer change. On longer layers, it uses recent layer times to space additional checks about **five seconds apart**. If a frame shows signs of failure, such as tangled filament, Print Watch immediately requests a second image. It asks K2 Klipper to pause only if the new image confirms the problem.

<div class="k2-image-gallery" markdown="block">

[![Bed debris alert with Retry homing](../../images/features/bed-debris-latest.png)](../../guides/03-print-watch.md#bed-debris-detected)
Bed debris during homing

[![Failed print alert with recovery options](../../images/features/failed-print-latest.png)](../../guides/03-print-watch.md#print-needs-attention)
Failed print during printing

</div>

## Extrusion failure detection through the CFS encoder

Print Watch compares the filament movement requested by K2 Klipper with the movement measured by the CFS encoder. This check can flag a feed problem even when the camera cannot see the nozzle. It runs independently of both camera models.

## On-demand model loading to limit memory use

Only one model occupies memory at a time. Bed inspection takes priority. Once the bed check ends, Print Watch releases the debris model. The failed-print model loads when printing starts, after homing and heating.

When K2 Klipper accepts a failure alert, Print Watch unloads the model. Monitoring starts again when the print resumes. Finishing or cancelling the job, or disabling the check, also releases the model.

## INT8 quantization for the K2 processor

The failed-print model uses Oliver Bravery’s PrintGuard Light weights. K2 Unlocked adapts MobileNetV4 to the full **640 × 360** chamber view and uses quantization-aware training for the classifier. INT8 quantization lets the processor use 8-bit integers for much of the work normally done with 32-bit floating-point values.

The NCNN model runner uses ARM NEON instructions on a single thread. Release tests compare the quantized model’s decisions with the full-precision model on frames from K2 Plus time-lapses.

## Hardware-decoded frames without JPEG conversion

[K2 Camera](../09-camera/overview.md#shared-hardware-decoding-for-print-watch-and-snapshots) decodes H.264 in hardware and supplies a full-view NV12 frame directly to the model runner. This skips JPEG encoding and decoding on every check. When a snapshot and Print Watch need the same frame, they share one decode. Print Watch receives its image before the JPEG is ready.

## More frequent checks and lower whole-printer CPU use

The default timed interval is **5 seconds**, compared with **25 seconds** reported for stock Creality’s spaghetti detector. The K2 failed-print model has about **41% more parameters**.

In the [K2 Plus active-print comparison](../02-performance-comparisons/01-performance.md), the whole printer averaged **31.32% CPU** on K2 Unlocked and **62.11%** on stock Creality. The camera processes also used less CPU (2.47% vs. 4.40%). The more frequent checks used more processing time for detection itself. The K2 model runner averaged 9.80% CPU, compared with 0.24% for the stock AI process.

[Print Watch settings](../03-touchscreen/29-touchscreen-print-watch-settings.md) · [Responding to Print Watch alerts](../../guides/03-print-watch.md)

If Print Watch reports a problem that isn't there, see [Print Watch false alerts](../../faq/12-print-watch-false-alerts.md).
