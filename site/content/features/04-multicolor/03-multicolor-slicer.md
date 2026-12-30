# Slicer integration

[Creality Bridge](../12-creality-bridge/overview.md) lets OrcaSlicer and Creality Print read the spools in your CFS over the local network. You can sync materials and colours before slicing without a Creality Cloud account.

<div class="k2-image-gallery" markdown="block">

<figure markdown="block">

[![Settings → Features → Creality Bridge](../../images/features/software.png)](../../images/features/software.png)

<figcaption markdown="span">Settings → Features → Creality Bridge</figcaption>

</figure>

<figure markdown="block">

[![Local Creality Print connection with Cloud off](../../images/features/cfs-bridge.png)](../../images/features/cfs-bridge.png)

<figcaption markdown="span">Local Creality Print connection with Cloud off</figcaption>

</figure>

</div>

**Before you connect**, [configure your slicer](../../guides/02-slicer-setup.md). Syncing spools leaves your Machine G-code unchanged.

In [OrcaSlicer](../../guides/02-slicer-setup.md#orcaslicer), use the **CrealityPrint** connection. In [Creality Print](../../guides/02-slicer-setup.md#creality-print), add the printer under **Device**.

Syncing updates the filament list in your slicer. [Filament mapping](04-multicolor-print.md) tells the printer which slot to use for each colour in a specific job.
