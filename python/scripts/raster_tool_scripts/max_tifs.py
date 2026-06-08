#!/usr/bin/env python3

import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling


primary_path = "fgmax0000_2025-12-31_b01_maxh.tif"
fallback_path = "V200k12_SIR_5m_h_15hrs.tif"
output_path = "BakerWest_V200k12_MaxDepth_0-6-maxmerge-15hrs.tif"

output_nodata = -9999.0

# For continuous rasters, bilinear is reasonable.
# For categorical or arrival-time threshold maps, use Resampling.nearest instead.
fallback_resampling = Resampling.bilinear


with rasterio.open(primary_path) as src_primary:
    primary = src_primary.read(1).astype(np.float32)
    profile = src_primary.profile.copy()

    primary_transform = src_primary.transform
    primary_crs = src_primary.crs
    primary_nodata = src_primary.nodata

    fallback_on_primary_grid = np.full(
        primary.shape,
        output_nodata,
        dtype=np.float32,
    )

    with rasterio.open(fallback_path) as src_fallback:
        reproject(
            source=rasterio.band(src_fallback, 1),
            destination=fallback_on_primary_grid,
            src_transform=src_fallback.transform,
            src_crs=src_fallback.crs,
            src_nodata=src_fallback.nodata,
            dst_transform=primary_transform,
            dst_crs=primary_crs,
            dst_nodata=output_nodata,
            resampling=fallback_resampling,
        )

    if primary_nodata is None:
        primary_valid = np.isfinite(primary)
    else:
        primary_valid = primary != primary_nodata

    fallback_valid = fallback_on_primary_grid != output_nodata

    merged = np.full(primary.shape, output_nodata, dtype=np.float32)

    both_valid = primary_valid & fallback_valid
    only_primary = primary_valid & ~fallback_valid
    only_fallback = ~primary_valid & fallback_valid

    merged[both_valid] = np.maximum(
        primary[both_valid],
        fallback_on_primary_grid[both_valid],
    )
    merged[only_primary] = primary[only_primary]
    merged[only_fallback] = fallback_on_primary_grid[only_fallback]

    profile.update(
        dtype="float32",
        nodata=output_nodata,
        crs=primary_crs,
        transform=primary_transform,
        height=src_primary.height,
        width=src_primary.width,
        count=1,
        compress="zstd",
    )

    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(merged, 1)
        dst.set_band_description(1, "maximum of primary and fallback")