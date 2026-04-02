"""
geoflows.gis_tools.postproc_utils

Reusable helpers for run-level postprocessing drivers.

These utilities support local drivers such as make_postproc.py by handling:

- parsing run IDs from _output_* directories
- auto-discovering run directories
- discovering transect IDs from GeoJSON or GPKG files
"""

from __future__ import annotations

import json
from pathlib import Path


def parse_run_id(run_dir: Path | str) -> str:
    """
    Parse run ID from a directory name like:

        _output_2026-03-13_UTC-2037_COMPLETE

    returning:

        2026-03-13_UTC-2037
    """
    run_dir = Path(run_dir)
    name = run_dir.name

    if not name.startswith("_output_"):
        raise ValueError(
            f"Expected run_dir name like '_output_YYYY-MM-DD_UTC-HHMM_COMPLETE', got: {name}"
        )

    run_id = name[len("_output_"):]

    for suffix in ("_COMPLETE", "_FAILED"):
        if run_id.endswith(suffix):
            run_id = run_id[: -len(suffix)]

    return run_id


def find_run_dir(base: Path | str = ".") -> Path:
    """
    Auto-detect a run directory in `base`.

    Preference:
      1. *_COMPLETE directories
      2. *_FAILED directories

    If multiple are found, chooses the lexicographically last one.
    """
    base = Path(base).resolve()

    complete = sorted(p for p in base.glob("_output_*_COMPLETE") if p.is_dir())
    failed = sorted(p for p in base.glob("_output_*_FAILED") if p.is_dir())

    candidates = complete if complete else failed

    if not candidates:
        raise FileNotFoundError(
            f"No _output_*_COMPLETE or _output_*_FAILED directory found in {base}"
        )

    if len(candidates) > 1:
        print("[postproc_utils] warning: multiple run directories found; using:")
        print(f"  {candidates[-1]}")
        print("[postproc_utils] other candidates:")
        for c in candidates[:-1]:
            print(f"  {c}")

    return candidates[-1]


def discover_transect_ids(
    transects_path: Path | str,
    *,
    layer: str = "transects",
) -> list[int]:
    """
    Discover available transect IDs from a GeoJSON or GPKG transect file.
    """
    transects_path = Path(transects_path).resolve()
    suffix = transects_path.suffix.lower()

    if not transects_path.exists():
        raise FileNotFoundError(f"transects_path does not exist: {transects_path}")

    if suffix in {".geojson", ".json"}:
        with transects_path.open("r", encoding="utf-8") as f:
            gj = json.load(f)

        ids = []
        for feat in gj.get("features", []):
            props = feat.get("properties", {})
            tid = props.get("transect_id")
            if tid is not None:
                ids.append(int(tid))

        ids = sorted(set(ids))
        if not ids:
            raise ValueError(f"No transect_id values found in {transects_path}")
        return ids

    if suffix == ".gpkg":
        try:
            import geopandas as gpd
        except ImportError as exc:
            raise ImportError(
                "discover_transect_ids for GPKG requires geopandas"
            ) from exc

        gdf = gpd.read_file(transects_path, layer=layer)
        if "transect_id" not in gdf.columns:
            raise ValueError(
                f"{transects_path} layer={layer!r} lacks required column 'transect_id'"
            )

        ids = sorted({int(v) for v in gdf["transect_id"].dropna().tolist()})
        if not ids:
            raise ValueError(
                f"No transect_id values found in {transects_path}, layer={layer!r}"
            )
        return ids

    raise ValueError(
        f"Unsupported transects_path suffix {suffix!r}; expected .geojson/.json or .gpkg"
    )