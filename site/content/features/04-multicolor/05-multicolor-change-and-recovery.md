# Filament changes and recovery

During a multicolour print, [Klipper](../05-klipper/02-klipper-cfs.md) switches spools according to the assignments for that job. The [spool indicators](../03-touchscreen/19-touchscreen-filament-change-progress.md) show which filament is loading or unloading.

With [automatic refill](../03-touchscreen/18-touchscreen-automatic-filament-refill.md) enabled, a spare spool can take over when the current one runs out. Both spools need the same material and exact colour code. If you refill the exhausted CFS spool while the remaining filament is still being used or cleared, you can enter its new material and colour when the printer permits that slot's edit. Other printing spools remain locked; this does not start a new load or unload operation.

<div class="k2-image-gallery" markdown="block">

<figure markdown="block">

[![Matching purple PLA spools in 1A and 1D](../../images/features/cfs-backup.png)](../../images/features/cfs-backup.png)

<figcaption markdown="span">Matching purple PLA spools in 1A and 1D</figcaption>

</figure>

<figure markdown="block">

[![Loading the backup spool in 1D](../../images/features/cfs-change.png)](../../images/features/cfs-change.png)

<figcaption markdown="span">Loading the backup spool in 1D</figcaption>

</figure>

</div>

If a CFS disconnects, the job keeps its slot assignments. Reconnect the unit and check the filament path before resuming. If a spool still has filament but the printer stops extruding, see [Filament may not be extruding](../../guides/03-print-watch.md#filament-may-not-be-extruding).
