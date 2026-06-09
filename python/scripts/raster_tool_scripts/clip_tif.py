#!/usr/bin/env python3

import numpy as np
import rasterio

# ============================================================
# User settings
# ============================================================

input_tif = "Demming_5m_ke-11_ArrivalTimeMap_nooksack_expanded_10m_Dt10min_0-720min.tif"
output_tif = "BakerWest_V200k11_ArrivalTimes_2-12hrs-runID-SIR.tif"

threshold = 7200.0

# ============================================================

with rasterio.open(input_tif) as src:

    data = src.read(1)
    profile = src.profile.copy()
    nodata = src.nodata

    result = data.copy()

    if nodata is not None:
        valid = data != nodata
        result[valid] = np.maximum(data[valid], threshold)
    else:
        result = np.maximum(data, threshold)

    with rasterio.open(output_tif, "w", **profile) as dst:
        dst.write(result, 1)

print(f"Wrote {output_tif}")