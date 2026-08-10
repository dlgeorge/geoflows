#!/usr/bin/env python3
"""
make_geometry_from_data.py

Create preprocessing geometry layers directly from D-Claw/GeoClaw
configuration .data files located in the current simulation directory.

Place this script next to files such as:

    gauges.data
    regions.data
    fgmax_grids.data
    topo.data

and run:

    python make_geometry_from_data.py

The script reads configuration files directly from the current working
directory, so geometry can be inspected before a simulation has been run
or manually created after a run. (Alternatively for post-run processing, see 
make_postproc_all.py.)

Outputs are written to:

    data_geometry/
        run_geometry.gpkg
        per-layer GeoJSON, CSV, and JSON files, depending on FORMATS

Edit the user settings below as needed.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Set


# ----------------------------------------------------------------------
# User-editable settings
# ----------------------------------------------------------------------

# Directory containing the .data files.
#
# None means use the directory from which this script is run.
# A path may also be supplied, for example:
#
#     DATA_DIR = Path("/path/to/application")
#
DATA_DIR: Optional[Path] = None

# Output directory, relative to DATA_DIR unless an absolute path is given.
OUTPUT_DIR = Path("data_geometry")

# Coordinate reference system assigned to generated GIS layers.
#
# Examples:
#   Mount Baker: EPSG:26910
#   Spirit Lake: EPSG:3740
#
# Set to None only if geometry_from_config explicitly supports CRS inference.
CRS: Optional[str] = "EPSG:26910"

# The combined GeoPackage is always written.
GPKG_NAME = "run_geometry.gpkg"

# Optional per-layer output formats.
# Valid values used by run_geometry are:
#   "gpkg", "geojson", "csv", "json"
FORMATS: Set[str] = {"gpkg", "geojson", "csv", "json"}

VERBOSE = True


# ----------------------------------------------------------------------
# Internals
# ----------------------------------------------------------------------

def _normalize_formats(formats: Set[str]) -> Set[str]:
    normalized = {
        value.strip().lower()
        for value in formats
        if value and value.strip()
    }
    normalized.add("gpkg")
    return normalized


def _resolve_data_dir() -> Path:
    if DATA_DIR is None:
        return Path.cwd().resolve()

    data_dir = Path(DATA_DIR).expanduser()
    if not data_dir.is_absolute():
        data_dir = Path.cwd() / data_dir

    return data_dir.resolve()


def _resolve_output_dir(data_dir: Path) -> Path:
    output_dir = Path(OUTPUT_DIR).expanduser()
    if not output_dir.is_absolute():
        output_dir = data_dir / output_dir

    return output_dir.resolve()


def _find_data_files(data_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in data_dir.glob("*.data")
        if path.is_file()
    )


def main() -> None:
    from geoflows.gis_tools.run_geometry import run_geometry

    data_dir = _resolve_data_dir()
    output_dir = _resolve_output_dir(data_dir)
    formats = _normalize_formats(FORMATS)

    if not data_dir.is_dir():
        raise NotADirectoryError(
            f"Configuration directory does not exist: {data_dir}"
        )

    data_files = _find_data_files(data_dir)
    if not data_files:
        raise FileNotFoundError(
            f"No .data files were found directly in: {data_dir}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    if VERBOSE:
        print("[make_geometry_from_data] configuration directory:")
        print(f"  {data_dir}")
        print("[make_geometry_from_data] discovered .data files:")
        for path in data_files:
            print(f"  {path.name}")
        print(f"[make_geometry_from_data] output directory: {output_dir}")
        print(f"[make_geometry_from_data] CRS: {CRS}")
        print(
            "[make_geometry_from_data] formats: "
            + ", ".join(sorted(formats))
        )

    # run_id is required by the wrapper API, although the current
    # run_geometry implementation does not use it internally.
    run_id = "configuration"

    written = run_geometry(
        run_dir=data_dir,
        out_dir=output_dir,
        run_id=run_id,
        gpkg_name=GPKG_NAME,
        formats=sorted(formats),
        crs=CRS,
        verbose=VERBOSE,
    )

    receipt = {
        "configuration_directory": str(data_dir),
        "data_files_found": [path.name for path in data_files],
        "output_directory": str(output_dir),
        "gpkg": str(output_dir / GPKG_NAME),
        "formats": sorted(formats),
        "crs": CRS,
        "layers": sorted((written.get("layers") or {}).keys()),
        "created_utc": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
    }

    receipt_path = output_dir / "geometry_from_data_receipt.json"
    receipt_path.write_text(
        json.dumps(receipt, indent=2) + "\n",
        encoding="utf-8",
    )

    if VERBOSE:
        print(f"[make_geometry_from_data] wrote receipt: {receipt_path}")


if __name__ == "__main__":
    main()
