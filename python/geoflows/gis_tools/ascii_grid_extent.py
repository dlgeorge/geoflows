#!/usr/bin/env python3
"""
ascii_grid_extent.py

Compatibility/convenience wrapper for extracting an ESRI ASCII-grid extent
to CSV.

Usage
-----
    python -m geoflows.gis_tools.ascii_grid_extent dem.asc

or:

    python -m geoflows.gis_tools.ascii_grid_extent \
        dem.asc dem_extent.csv

For conversion to GeoJSON or GeoPackage, use:

    python -m geoflows.gis_tools.bbox_convert ...
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .bbox import BoundingBox


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write an ESRI ASCII-grid extent to CSV."
    )

    parser.add_argument("infile", type=Path)
    parser.add_argument("outfile", type=Path, nargs="?")

    args = parser.parse_args()

    outfile = args.outfile or args.infile.with_suffix(".csv")

    bbox = BoundingBox.from_ascii_grid(args.infile)
    bbox.to_csv(outfile)

    print(f"Wrote: {outfile}")


if __name__ == "__main__":
    main()