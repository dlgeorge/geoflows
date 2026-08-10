#!/usr/bin/env python3
"""
vector_extent.py

Read the total bounding extent of a vector dataset and write it to CSV.

Supported inputs are any vector formats readable by GeoPandas, including
GeoJSON, GeoPackage, Shapefile, and others supported by the installed
GDAL/Fiona/Pyogrio stack.

The output CSV contains one row with:

    xmin,ymin,xmax,ymax

Examples
--------
From anywhere that the geoflows package is importable:

    python -m geoflows.gis_tools.vector_extent input.geojson

This writes:

    input.csv

An explicit output filename may also be given:

    python -m geoflows.gis_tools.vector_extent \
        SandyBluff_src1.geojson SandyBluff_src1.csv

GeoPackage example:

    python -m geoflows.gis_tools.vector_extent area.gpkg area_extent.csv

Python usage
------------
The underlying function can also be imported:

    from geoflows.gis_tools.vector_extent import write_extent_csv

    write_extent_csv("area.geojson", "area_extent.csv")

Notes
-----
For datasets containing multiple features, the output extent is the bounding
box of all features in the dataset.

For container formats containing multiple vector layers, such as some
GeoPackages or File Geodatabases, a specific layer may need to be selected.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd


@dataclass(frozen=True)
class BoundingBox:
    """Axis-aligned bounding box."""

    xmin: float
    ymin: float
    xmax: float
    ymax: float

    @property
    def width(self) -> float:
        return self.xmax - self.xmin

    @property
    def height(self) -> float:
        return self.ymax - self.ymin


def get_vector_extent(
    infile: str | Path,
    *,
    layer: str | None = None,
) -> BoundingBox:
    """
    Return the total bounding extent of a vector dataset.

    Parameters
    ----------
    infile
        Input vector dataset.
    layer
        Optional layer name for multi-layer vector datasets.

    Returns
    -------
    BoundingBox
        Bounding extent as xmin, ymin, xmax, ymax.
    """
    infile = Path(infile)

    if layer is None:
        gdf = gpd.read_file(infile)
    else:
        gdf = gpd.read_file(infile, layer=layer)

    if gdf.empty:
        raise ValueError(f"No features found in {infile}")

    xmin, ymin, xmax, ymax = gdf.total_bounds

    return BoundingBox(
        xmin=float(xmin),
        ymin=float(ymin),
        xmax=float(xmax),
        ymax=float(ymax),
    )


def write_extent_csv(
    infile: str | Path,
    outfile: str | Path | None = None,
    *,
    layer: str | None = None,
) -> Path:
    """
    Write the total bounding extent of a vector dataset to CSV.

    If outfile is omitted, the output filename is formed by replacing the
    input suffix with '.csv'.
    """
    infile = Path(infile)

    if outfile is None:
        outfile = infile.with_suffix(".csv")
    else:
        outfile = Path(outfile)

    bbox = get_vector_extent(infile, layer=layer)

    outfile.write_text(
        "xmin,ymin,xmax,ymax\n"
        f"{bbox.xmin:.16g},"
        f"{bbox.ymin:.16g},"
        f"{bbox.xmax:.16g},"
        f"{bbox.ymax:.16g}\n",
        encoding="utf-8",
    )

    return outfile


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write the bounding extent of a vector dataset to CSV."
    )

    parser.add_argument(
        "infile",
        type=Path,
        help="Input vector dataset.",
    )

    parser.add_argument(
        "outfile",
        type=Path,
        nargs="?",
        help="Output CSV. Default: input filename with .csv suffix.",
    )

    parser.add_argument(
        "--layer",
        help="Layer name for multi-layer datasets such as GeoPackages.",
    )

    args = parser.parse_args()

    outfile = write_extent_csv(
        args.infile,
        args.outfile,
        layer=args.layer,
    )

    print(f"Wrote: {outfile}")


if __name__ == "__main__":
    main()