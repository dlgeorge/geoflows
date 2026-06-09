#!/usr/bin/env python3

import numpy as np
import rasterio

# ============================================================
# User settings
# ============================================================

input_tif = "fgmax0000_2025-12-31_b01_maxh.tif"
mask_tif = "../arrivaltimes/BakerWest_V200k11_ArrivalTimes_0-2hrs-runID-2025-12-31.tif"
output_tif = "BakerWest_V200k11_MaxDepth_0-2hrs-runID-2025-12-31.tif"

output_nodata = -9999.0

# ============================================================

with rasterio.open(input_tif) as src_input:

    input_data = src_input.read(1)
    profile = src_input.profile.copy()

    with rasterio.open(mask_tif) as src_mask:

        if (
            src_input.width != src_mask.width
            or src_input.height != src_mask.height
        ):
            raise ValueError(
                "Input and mask rasters have different dimensions."
            )

        mask_data = src_mask.read(1)
        mask_nodata = src_mask.nodata

        if mask_nodata is None:
            raise ValueError(
                "Mask raster does not have a nodata value defined."
            )

        mask_valid = mask_data != mask_nodata

        output = np.full(
            input_data.shape,
            output_nodata,
            dtype=np.float32,
        )

        output[mask_valid] = input_data[mask_valid]

    profile.update(
        dtype="float32",
        nodata=output_nodata,
        compress="zstd",
    )

    with rasterio.open(output_tif, "w", **profile) as dst:
        dst.write(output, 1)

print(f"Wrote {output_tif}")