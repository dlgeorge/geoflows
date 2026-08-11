#!/usr/bin/env python3
"""
vector_extent.py

Compatibility/convenience wrapper for extracting the total bounding extent
of a vector dataset to CSV.

Usage
-----
    python -m geoflows.gis_tools.vector_extent input.geojson

    python -m geoflows.gis_tools.vector_extent \
        input.gpkg extent.csv

For general bbox format conversion, use:

    python -m geoflows.gis_tools.bbox_convert ...
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .bbox import BoundingBox


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write a vector dataset's bounding extent to CSV."
    )

    parser.add_argument("infile", type=Path)
    parser.add_argument("outfile", type=Path, nargs="?")

    parser.add_argument(
        "--layer",
        help="Layer for multi-layer vector datasets.",
    )

    args = parser.parse_args()

    outfile = args.outfile or args.infile.with_suffix(".csv")

    bbox, _ = BoundingBox.from_vector(
        args.infile,
        layer=args.layer,
    )

    bbox.to_csv(outfile)

    print(f"Wrote: {outfile}")


if __name__ == "__main__":
    main()