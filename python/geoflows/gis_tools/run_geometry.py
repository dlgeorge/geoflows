from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Sequence

from .geometry_from_config import export_run_geometries_from_config


def run_geometry(
    *,
    run_dir: Path | str,
    out_dir: Path | str,
    run_id: str,
    gpkg_name: str = "run_geometry.gpkg",
    formats: Sequence[str] = ("gpkg", "geojson", "csv", "json"),
    crs: str = "EPSG:32610",
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Write geometry products into out_dir:
      - combined GPKG (always)
      - optional per-layer GeoJSON/CSV/JSON (based on formats)
    """
    run_dir = Path(run_dir).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    fmts = {f.strip().lower() for f in formats if f}
    write_geojson = "geojson" in fmts
    write_csv = "csv" in fmts
    write_json = "json" in fmts

    written = export_run_geometries_from_config(
        run_dir,
        out_dir=out_dir,
        crs=crs,
        gpkg_name=gpkg_name,
        write_geojson=write_geojson,
        write_csv=write_csv,
        write_json=write_json,
    )

    if verbose:
        # show what it says it wrote
        layer_keys = sorted((written.get("layers") or {}).keys())
        print(f"[run_geometry] layers: {layer_keys}")
        print(f"[run_geometry] out_dir: {out_dir}")

    return written
