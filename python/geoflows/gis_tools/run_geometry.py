from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Sequence

from .geometry_from_config import GeometryBundle
from .geometry_from_config import export_run_geometry


def run_geometry(
    *,
    geometry: GeometryBundle,
    out_dir: Path | str,
    gpkg_path: Path | str,
    formats: Sequence[str] = ("gpkg", "geojson", "csv", "json"),
    crs: Optional[str] = None,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Write geometry products into out_dir and a combined gpkg_path.

    Currently delegates to export_run_geometry (which writes:
      - a combined run_geometry.gpkg
      - per-layer sidecars (.geojson/.csv/.json)
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fmts = {f.lower() for f in formats}
    write_geojson = "geojson" in fmts
    write_csv = "csv" in fmts
    write_json = "json" in fmts

    # export_run_geometry decides the directory as sim_root/postproc/geometry/<run_id>
    # We want *exactly* out_dir, so pass sim_root/run_id accordingly:
    sim_root = out_dir.parent.parent  # .../postproc/geometry/<runid> -> sim_root
    run_id = out_dir.name

    created = export_run_geometry(
        geometry.run_dir,
        sim_root=sim_root,
        run_id=run_id,
        crs=crs or geometry.crs,
        gpkg_name=Path(gpkg_path).name,
        write_geojson=write_geojson,
        write_csv=write_csv,
        write_json=write_json,
    )

    if verbose:
        print(f"[run_geometry] wrote {len(created)} products under {out_dir}")

    return {"created": {k: str(v) for k, v in created.items()}}
