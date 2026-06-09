#!/usr/bin/env python3

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.warp import reproject, Resampling


# ============================================================
# User settings
# ============================================================


primary_path = "BakerWest_V200k11_ArrivalTimes_0-2hrs-runID-2025-12-31.tif"
fallback_path = "BakerWest_V200k11_ArrivalTimes_2-12hrs-runID-SIR.tif"
output_path = "BakerWest_V200k11_ArrivalTimes_0-2-merge-12hrs.tif"

# Set this if either input file is missing a CRS.
# Examples:
#   "EPSG:26910"
#   "EPSG:3740"
#
# Set to None to use CRS from the primary raster.
manual_crs = "EPSG:3740"

output_nodata = -9999.0

# ============================================================


with rasterio.open(primary_path) as src_primary:

    primary = src_primary.read(1).astype(np.float32)
    profile = src_primary.profile.copy()

    primary_transform = src_primary.transform
    primary_nodata = src_primary.nodata

    if src_primary.crs is not None:
        primary_crs = src_primary.crs
    elif manual_crs is not None:
        primary_crs = CRS.from_string(manual_crs)
        print(f"Primary CRS missing. Using {primary_crs}")
    else:
        raise ValueError(
            "Primary raster has no CRS and manual_crs is None."
        )

    fallback_on_primary_grid = np.full(
        primary.shape,
        output_nodata,
        dtype=np.float32,
    )

    with rasterio.open(fallback_path) as src_fallback:

        if src_fallback.crs is not None:
            fallback_crs = src_fallback.crs
        elif manual_crs is not None:
            fallback_crs = CRS.from_string(manual_crs)
            print(f"Fallback CRS missing. Using {fallback_crs}")
        else:
            raise ValueError(
                "Fallback raster has no CRS and manual_crs is None."
            )

        reproject(
            source=rasterio.band(src_fallback, 1),
            destination=fallback_on_primary_grid,
            src_transform=src_fallback.transform,
            src_crs=fallback_crs,
            src_nodata=src_fallback.nodata,
            dst_transform=primary_transform,
            dst_crs=primary_crs,
            dst_nodata=output_nodata,
            resampling=Resampling.nearest,
        )

    if primary_nodata is None:
        raise ValueError(
            "Primary raster has no nodata value defined."
        )

    primary_is_nodata = primary == primary_nodata

    merged = np.where(
        primary_is_nodata,
        fallback_on_primary_grid,
        primary,
    ).astype(np.float32)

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
        dst.set_band_description(1, "merge 0-2hrs and 2-12hrs")

print(f"Wrote {output_path}")