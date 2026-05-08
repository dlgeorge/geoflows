# geoflows/region_tools.py

from __future__ import annotations

import csv
from pathlib import Path


def read_region_rectangles(csv_path="regions.csv"):
    """
    Read rectangular regions from CSV.

    Expected columns:
        id,name,xmin,ymin,xmax,ymax
    """
    regions = []

    with Path(csv_path).open(newline="") as f:
        reader = csv.DictReader(f)

        for row in reader:
            regions.append({
                "id": int(row["id"]),
                "name": row["name"],
                "xmin": float(row["xmin"]),
                "xmax": float(row["xmax"]),
                "ymin": float(row["ymin"]),
                "ymax": float(row["ymax"]),
            })

    return regions