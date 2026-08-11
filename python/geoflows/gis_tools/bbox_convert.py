#!/usr/bin/env python3
"""
bbox_convert.py

Convert bounding-box information between common GIS formats.

Supported inputs
----------------
    .csv
    .geojson
    .gpkg
    .shp
    .asc
    and other vector formats readable by GeoPandas

Supported outputs
-----------------
    .csv
    .geojson
    .gpkg

All inputs are reduced to a single axis-aligned bounding rectangle:

    xmin, ymin, xmax, ymax

CSV input
---------
Column order does not matter.

Recognized schemas include:

    xmin,ymin,xmax,ymax

or:

    x1,y1,x2,y2

For x1/y1/x2/y2, the coordinate pairs are interpreted as opposite
corners; their order does not matter.

Examples
--------
ASCII grid -> CSV:

    python -m geoflows.gis_tools.bbox_convert \
        dem.asc dem_extent.csv

ASCII grid -> GeoJSON:

    python -m geoflows.gis_tools.bbox_convert \
        dem.asc dem_extent.geojson

ASCII grid -> GeoPackage:

    python -m geoflows.gis_tools.bbox_convert \
        dem.asc dem_extent.gpkg \
        --crs EPSG:26910

CSV -> GeoJSON:

    python -m geoflows.gis_tools.bbox_convert \
        extent.csv extent.geojson

CSV -> GeoPackage:

    python -m geoflows.gis_tools.bbox_convert \
        extent.csv extent.gpkg \
        --crs EPSG:26910

GeoJSON -> CSV:

    python -m geoflows.gis_tools.bbox_convert \
        extent.geojson extent.csv

GeoPackage -> CSV:

    python -m geoflows.gis_tools.bbox_convert \
        extent.gpkg extent.csv

GeoPackage -> GeoPackage:

    python -m geoflows.gis_tools.bbox_convert \
        source.gpkg extent.gpkg

The CRS is copied automatically when the input vector dataset has a CRS.

Multi-layer GeoPackage input:

    python -m geoflows.gis_tools.bbox_convert \
        geometry.gpkg extent.csv \
        --layer source_polygon

Explicit CRS assignment
-----------------------
For sources without CRS metadata, such as CSV or ASCII grids:

    --crs EPSG:26910

assigns that CRS to GeoPackage output.

This option assigns a CRS; it does NOT transform coordinates.

GeoJSON output
--------------
GeoJSON output contains the native coordinates of the bounding box but
does not contain CRS metadata.

Because GeoJSON normally assumes WGS84, projected GeoJSON coordinates
may need to have their CRS assigned manually when opened in GIS software.
Use GeoPackage when persistent CRS information is desired.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .bbox import BoundingBox


def output_format(path: Path) -> str:
    """Determine supported output format from filename suffix."""
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return "csv"

    if suffix in {".geojson", ".json"}:
        return "geojson"

    if suffix == ".gpkg":
        return "gpkg"

    raise ValueError(
        f"Unsupported output format: {suffix}. "
        "Supported outputs are .csv, .geojson, and .gpkg."
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Convert bounding-box information between CSV, "
            "vector, and ESRI ASCII-grid formats."
        )
    )

    parser.add_argument(
        "infile",
        type=Path,
        help="Input bbox, vector dataset, or ESRI ASCII grid.",
    )

    parser.add_argument(
        "outfile",
        type=Path,
        help="Output .csv, .geojson, or .gpkg file.",
    )

    parser.add_argument(
        "--crs",
        help=(
            "CRS to assign when the input has no CRS, "
            "e.g. EPSG:26910. Does not reproject coordinates."
        ),
    )

    parser.add_argument(
        "--layer",
        help=(
            "Input layer for multi-layer vector datasets "
            "such as GeoPackages."
        ),
    )

    parser.add_argument(
        "--output-layer",
        help="Layer name for GeoPackage output.",
    )

    args = parser.parse_args()

    bbox, input_crs = BoundingBox.from_file(
        args.infile,
        layer=args.layer,
    )

    fmt = output_format(args.outfile)

    if fmt == "csv":
        bbox.to_csv(args.outfile)

    elif fmt == "geojson":
        bbox.to_geojson(args.outfile)

    elif fmt == "gpkg":
        crs = args.crs or input_crs

        if crs is None:
            parser.error(
                "GeoPackage output requires a CRS. "
                "Specify one with --crs, e.g. --crs EPSG:26910."
            )

        bbox.to_gpkg(
            args.outfile,
            crs=crs,
            layer=args.output_layer,
        )

    print(
        f"Extent: "
        f"xmin={bbox.xmin:.16g}, "
        f"ymin={bbox.ymin:.16g}, "
        f"xmax={bbox.xmax:.16g}, "
        f"ymax={bbox.ymax:.16g}"
    )

    print(f"Wrote: {args.outfile}")


if __name__ == "__main__":
    main()