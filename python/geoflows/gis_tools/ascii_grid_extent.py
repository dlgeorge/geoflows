#!/usr/bin/env python3
"""
ascii_grid_extent.py

Read the header of an ESRI ASCII grid and write its bounding box as either
CSV or GeoJSON.

The ASCII grid header is expected to contain:

    ncols
    nrows
    xllcorner or xllcenter
    yllcorner or yllcenter
    cellsize or cell
    NODATA_value   # optional for this utility

Examples
--------
Write CSV:

    python -m geoflows.gis_tools.ascii_grid_extent dem.asc

This writes:

    dem.csv

Write GeoJSON:

    python -m geoflows.gis_tools.ascii_grid_extent \
        dem.asc --format geojson

This writes:

    dem.geojson

Explicit output filename:

    python -m geoflows.gis_tools.ascii_grid_extent \
        dem.asc dem_extent.geojson

Specify a CRS for GeoJSON output:

    python -m geoflows.gis_tools.ascii_grid_extent \
        dem.asc dem_extent.geojson \
        --crs EPSG:26910

Python usage
------------
    from geoflows.gis_tools.ascii_grid_extent import (
        read_ascii_grid_extent,
        write_extent_csv,
        write_extent_geojson,
    )

    bbox = read_ascii_grid_extent("dem.asc")
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BoundingBox:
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


def read_ascii_grid_header(path: str | Path) -> dict[str, float]:
    """
    Read the standard ESRI ASCII grid header.
    """
    path = Path(path)

    header = {}

    with path.open("r", encoding="utf-8") as f:
        for _ in range(6):
            line = f.readline()
            if not line:
                break

            parts = line.split()
            if len(parts) < 2:
                continue

            key = parts[0].lower()
            value = parts[1]

            if key in {"ncols", "nrows"}:
                header[key] = int(value)
            else:
                header[key] = float(value)

    if "cellsize" not in header and "cell" in header:
        header["cellsize"] = header["cell"]

    required = {"ncols", "nrows", "cellsize"}
    missing = required - header.keys()
    if missing:
        raise ValueError(
            f"Missing required ASCII grid header field(s): {sorted(missing)}"
        )

    has_corner = "xllcorner" in header and "yllcorner" in header
    has_center = "xllcenter" in header and "yllcenter" in header

    if not (has_corner or has_center):
        raise ValueError(
            "Header must contain either xllcorner/yllcorner "
            "or xllcenter/yllcenter."
        )

    return header


def read_ascii_grid_extent(path: str | Path) -> BoundingBox:
    """
    Return the outer raster-cell-edge extent of an ESRI ASCII grid.
    """
    h = read_ascii_grid_header(path)

    ncols = h["ncols"]
    nrows = h["nrows"]
    dx = h["cellsize"]

    if "xllcorner" in h:
        xmin = h["xllcorner"]
        ymin = h["yllcorner"]
    else:
        xmin = h["xllcenter"] - 0.5 * dx
        ymin = h["yllcenter"] - 0.5 * dx

    xmax = xmin + ncols * dx
    ymax = ymin + nrows * dx

    return BoundingBox(
        xmin=float(xmin),
        ymin=float(ymin),
        xmax=float(xmax),
        ymax=float(ymax),
    )


def write_extent_csv(
    infile: str | Path,
    outfile: str | Path | None = None,
) -> Path:
    infile = Path(infile)

    if outfile is None:
        outfile = infile.with_suffix(".csv")
    else:
        outfile = Path(outfile)

    bbox = read_ascii_grid_extent(infile)

    outfile.write_text(
        "xmin,ymin,xmax,ymax\n"
        f"{bbox.xmin:.16g},"
        f"{bbox.ymin:.16g},"
        f"{bbox.xmax:.16g},"
        f"{bbox.ymax:.16g}\n",
        encoding="utf-8",
    )

    return outfile


def write_extent_geojson(
    infile: str | Path,
    outfile: str | Path | None = None,
    *,
    crs: str | None = None,
) -> Path:
    infile = Path(infile)

    if outfile is None:
        outfile = infile.with_suffix(".geojson")
    else:
        outfile = Path(outfile)

    bbox = read_ascii_grid_extent(infile)

    coords = [[
        [bbox.xmin, bbox.ymin],
        [bbox.xmin, bbox.ymax],
        [bbox.xmax, bbox.ymax],
        [bbox.xmax, bbox.ymin],
        [bbox.xmin, bbox.ymin],
    ]]

    feature_collection = {
        "type": "FeatureCollection",
        "name": infile.stem,
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": coords,
                },
            }
        ],
    }

    # Optional legacy-style CRS member for compatibility with GIS software.
    if crs is not None:
        feature_collection["crs"] = {
            "type": "name",
            "properties": {
                "name": crs,
            },
        }

    outfile.write_text(
        json.dumps(feature_collection, indent=2) + "\n",
        encoding="utf-8",
    )

    return outfile


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Read an ESRI ASCII grid header and write its raster extent "
            "as CSV or GeoJSON."
        )
    )

    parser.add_argument(
        "infile",
        type=Path,
        help="Input ESRI ASCII grid.",
    )

    parser.add_argument(
        "outfile",
        type=Path,
        nargs="?",
        help="Output filename.",
    )

    parser.add_argument(
        "--format",
        choices=("csv", "geojson"),
        help="Output format. If omitted, inferred from outfile suffix; "
             "otherwise defaults to CSV.",
    )

    parser.add_argument(
        "--crs",
        help="Optional CRS string for GeoJSON, e.g. EPSG:26910.",
    )

    args = parser.parse_args()

    fmt = args.format

    if fmt is None and args.outfile is not None:
        suffix = args.outfile.suffix.lower()
        if suffix in {".geojson", ".json"}:
            fmt = "geojson"
        elif suffix == ".csv":
            fmt = "csv"

    if fmt is None:
        fmt = "csv"

    if fmt == "csv":
        outfile = write_extent_csv(args.infile, args.outfile)
    else:
        outfile = write_extent_geojson(
            args.infile,
            args.outfile,
            crs=args.crs,
        )

    print(f"Wrote: {outfile}")


if __name__ == "__main__":
    main()