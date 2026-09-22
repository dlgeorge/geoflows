#!/usr/bin/env python3
"""
Compute source geometry and volume from a base DEM and a slip-surface DEM.

The slip-surface raster defines the source grid and footprint.  The base DEM is
warped/resampled onto that grid, then source depth is

    depth = base_dem - slip_surface_dem

over valid slip-surface cells.

Outputs
-------
<stem>.json
    Summary/provenance including area, volume, mean depth, maximum depth,
    raster/grid information, and resampling method.

<stem>.geojson
    Polygonized source footprint with the same summary attributes.

By default, nonpositive depths are excluded from the source calculations and
footprint.  Use --include-nonpositive to instead use all cells where both DEMs
are valid.

Requires
--------
numpy, rasterio
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import shapes
from rasterio.warp import reproject


RESAMPLING = {
    "nearest": Resampling.nearest,
    "bilinear": Resampling.bilinear,
    "cubic": Resampling.cubic,
}


def _crs_string(crs) -> str | None:
    if crs is None:
        return None
    epsg = crs.to_epsg()
    return f"EPSG:{epsg}" if epsg is not None else crs.to_string()


def _finite_stats(values: np.ndarray) -> dict[str, float]:
    if values.size == 0:
        raise ValueError("No source cells remain after masking.")
    return {
        "minimum_depth_m": float(np.min(values)),
        "mean_depth_m": float(np.mean(values)),
        "maximum_depth_m": float(np.max(values)),
    }


def _json_value(value: Any) -> Any:
    """Convert numpy scalars and other simple values to JSON-safe values."""
    if isinstance(value, np.generic):
        return value.item()
    return value


def _polygonized_geometry(mask: np.ndarray, transform) -> dict[str, Any]:
    """
    Polygonize a boolean mask and return a GeoJSON geometry.

    Multiple disconnected pieces are represented as a MultiPolygon. Interior
    rings produced by raster polygonization are retained.
    """
    polygons: list[list[list[list[float]]]] = []

    data = mask.astype(np.uint8)
    for geom, value in shapes(data, mask=mask, transform=transform):
        if int(value) != 1:
            continue

        if geom["type"] == "Polygon":
            polygons.append(geom["coordinates"])
        elif geom["type"] == "MultiPolygon":
            polygons.extend(geom["coordinates"])
        else:
            raise ValueError(f"Unexpected polygonized geometry: {geom['type']}")

    if not polygons:
        raise ValueError("Source footprint is empty.")

    if len(polygons) == 1:
        return {"type": "Polygon", "coordinates": polygons[0]}

    return {"type": "MultiPolygon", "coordinates": polygons}


def compute_source_geometry(
    base_dem: str | Path,
    slip_surface_dem: str | Path,
    *,
    source_id: str | None = None,
    output_json: str | Path | None = None,
    output_geojson: str | Path | None = None,
    resampling: str = "bilinear",
    positive_depth_only: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Compute source volume/statistics and source-footprint geometry.

    The slip-surface DEM is the target grid. The base DEM is resampled onto
    that grid using rasterio.warp.reproject.

    Parameters
    ----------
    base_dem
        Pre-failure/base topographic DEM.
    slip_surface_dem
        Slip-surface DEM. Its valid-data cells define the candidate source
        footprint and its grid is used for the calculation.
    source_id
        Optional source identifier such as "V15".
    output_json, output_geojson
        Output paths. If omitted, names are derived from slip_surface_dem.
    resampling
        Resampling used for the base DEM: nearest, bilinear, or cubic.
        Default: bilinear.
    positive_depth_only
        If True (default), only cells with base - slip > 0 are included.

    Returns
    -------
    summary, feature_collection
    """
    base_dem = Path(base_dem)
    slip_surface_dem = Path(slip_surface_dem)

    if resampling not in RESAMPLING:
        raise ValueError(
            f"Unsupported resampling {resampling!r}; "
            f"choose from {', '.join(RESAMPLING)}"
        )

    if output_json is None:
        output_json = slip_surface_dem.with_name(
            slip_surface_dem.stem + "_source.json"
        )
    else:
        output_json = Path(output_json)

    if output_geojson is None:
        output_geojson = slip_surface_dem.with_name(
            slip_surface_dem.stem + "_source.geojson"
        )
    else:
        output_geojson = Path(output_geojson)

    with rasterio.open(slip_surface_dem) as slip:
        if slip.crs is None:
            raise ValueError(f"{slip_surface_dem} has no CRS.")
        if not slip.crs.is_projected:
            raise ValueError(
                f"{slip_surface_dem} must use a projected CRS so cell area "
                "and volume can be computed in linear units."
            )

        slip_arr = slip.read(1, masked=True).astype(np.float64)
        dst_transform = slip.transform
        dst_crs = slip.crs
        dst_height = slip.height
        dst_width = slip.width

        # Affine determinant gives cell area even if the raster is rotated.
        cell_area = abs(
            dst_transform.a * dst_transform.e
            - dst_transform.b * dst_transform.d
        )
        if not math.isfinite(cell_area) or cell_area <= 0:
            raise ValueError("Invalid slip-surface raster cell area.")

        slip_valid = ~np.ma.getmaskarray(slip_arr)
        slip_data = np.asarray(slip_arr.filled(np.nan), dtype=np.float64)

        slip_bounds = {
            "left": float(slip.bounds.left),
            "bottom": float(slip.bounds.bottom),
            "right": float(slip.bounds.right),
            "top": float(slip.bounds.top),
        }

    with rasterio.open(base_dem) as base:
        if base.crs is None:
            raise ValueError(f"{base_dem} has no CRS.")

        # Warp the base DEM onto the exact slip-surface grid.
        base_on_slip = np.full(
            (dst_height, dst_width), np.nan, dtype=np.float64
        )

        src_nodata = base.nodata
        reproject(
            source=rasterio.band(base, 1),
            destination=base_on_slip,
            src_transform=base.transform,
            src_crs=base.crs,
            src_nodata=src_nodata,
            dst_transform=dst_transform,
            dst_crs=dst_crs,
            dst_nodata=np.nan,
            resampling=RESAMPLING[resampling],
            init_dest_nodata=True,
        )

        base_crs_string = _crs_string(base.crs)
        base_resolution = [
            float(abs(base.transform.a)),
            float(abs(base.transform.e)),
        ]

    valid = slip_valid & np.isfinite(slip_data) & np.isfinite(base_on_slip)
    depth = base_on_slip - slip_data

    if positive_depth_only:
        source_mask = valid & (depth > 0.0)
    else:
        source_mask = valid

    n_candidate = int(np.count_nonzero(slip_valid))
    n_valid = int(np.count_nonzero(valid))
    n_source = int(np.count_nonzero(source_mask))

    if n_source == 0:
        raise ValueError("No source cells remain after applying masks.")

    source_depth = depth[source_mask]
    stats = _finite_stats(source_depth)

    area_m2 = float(n_source * cell_area)
    volume_m3 = float(np.sum(source_depth, dtype=np.float64) * cell_area)

    geometry = _polygonized_geometry(source_mask, dst_transform)

    summary: dict[str, Any] = {
        "source_id": source_id,
        "base_dem": base_dem.name,
        "slip_surface_dem": slip_surface_dem.name,
        "calculation": "depth = base_dem - slip_surface_dem",
        "positive_depth_only": bool(positive_depth_only),
        "resampling": {
            "raster_resampled": "base_dem",
            "target_grid": "slip_surface_dem",
            "method": resampling,
        },
        "crs": _crs_string(dst_crs),
        "slip_surface_grid": {
            "width": int(dst_width),
            "height": int(dst_height),
            "resolution": [
                float(abs(dst_transform.a)),
                float(abs(dst_transform.e)),
            ],
            "cell_area_m2": float(cell_area),
            "bounds": slip_bounds,
        },
        "base_dem_original": {
            "crs": base_crs_string,
            "resolution": base_resolution,
        },
        "candidate_slip_surface_cell_count": n_candidate,
        "valid_overlap_cell_count": n_valid,
        "source_cell_count": n_source,
        "area_m2": area_m2,
        "area_km2": area_m2 / 1.0e6,
        "volume_m3": volume_m3,
        "volume_million_m3": volume_m3 / 1.0e6,
        **stats,
        "created_utc": datetime.now(timezone.utc).isoformat(),
    }

    # Omit a meaningless null ID from the GeoJSON properties if none supplied.
    properties = {
        k: _json_value(v)
        for k, v in summary.items()
        if k
        in {
            "source_id",
            "area_m2",
            "area_km2",
            "volume_m3",
            "volume_million_m3",
            "minimum_depth_m",
            "mean_depth_m",
            "maximum_depth_m",
            "source_cell_count",
        }
        and not (k == "source_id" and v is None)
    }

    feature_collection: dict[str, Any] = {
        "type": "FeatureCollection",
        "name": source_id or slip_surface_dem.stem,
        "crs": {
            "type": "name",
            "properties": {"name": _crs_string(dst_crs)},
        },
        "features": [
            {
                "type": "Feature",
                "properties": properties,
                "geometry": geometry,
            }
        ],
    }

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_geojson.parent.mkdir(parents=True, exist_ok=True)

    with output_json.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")

    with output_geojson.open("w", encoding="utf-8") as f:
        json.dump(feature_collection, f, indent=2)
        f.write("\n")

    return summary, feature_collection


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compute source area, volume, depth statistics, and footprint "
            "from a base DEM and slip-surface DEM."
        )
    )
    parser.add_argument("base_dem", type=Path)
    parser.add_argument("slip_surface_dem", type=Path)
    parser.add_argument(
        "--source-id",
        help="Source identifier, e.g. V15, V66, or V100.",
    )
    parser.add_argument(
        "--json",
        dest="output_json",
        type=Path,
        help="Output JSON path. Default: <slip-stem>_source.json",
    )
    parser.add_argument(
        "--geojson",
        dest="output_geojson",
        type=Path,
        help="Output GeoJSON path. Default: <slip-stem>_source.geojson",
    )
    parser.add_argument(
        "--resampling",
        choices=sorted(RESAMPLING),
        default="bilinear",
        help="Base-DEM resampling method (default: bilinear).",
    )
    parser.add_argument(
        "--include-nonpositive",
        action="store_true",
        help=(
            "Include all valid overlapping slip-surface cells, including "
            "zero/negative base-minus-slip depths."
        ),
    )

    args = parser.parse_args()

    summary, _ = compute_source_geometry(
        args.base_dem,
        args.slip_surface_dem,
        source_id=args.source_id,
        output_json=args.output_json,
        output_geojson=args.output_geojson,
        resampling=args.resampling,
        positive_depth_only=not args.include_nonpositive,
    )

    print(f"Source:        {summary.get('source_id') or '(unspecified)'}")
    print(f"Area:          {summary['area_km2']:.6f} km^2")
    print(f"Volume:        {summary['volume_m3']:.6f} m^3")
    print(f"Volume:        {summary['volume_million_m3']:.6f} M m^3")
    print(f"Mean depth:    {summary['mean_depth_m']:.6f} m")
    print(f"Maximum depth: {summary['maximum_depth_m']:.6f} m")


if __name__ == "__main__":
    main()
