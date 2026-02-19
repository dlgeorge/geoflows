from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import geopandas as gpd

from .writers import gdf_from_bboxes, gdf_from_points, write_vector_products


def _get_run_config_path(run_dir: Path) -> Path:
    p = run_dir / "provenance" / "run_config.json"
    if not p.is_file():
        raise FileNotFoundError(f"Missing {p}")
    return p


def _load_json(path: Path) -> Dict[str, Any]:
    import json
    return json.loads(path.read_text())


def _domain_bbox_from_claw_kv(claw_kv: Dict[str, Any]) -> Dict[str, Any]:
    lower = claw_kv.get("lower")
    upper = claw_kv.get("upper")
    if not (isinstance(lower, list) and isinstance(upper, list) and len(lower) == 2 and len(upper) == 2):
        raise ValueError("claw.data kv missing lower/upper 2-vectors")
    return {
        "name": "domain",
        "xmin": float(lower[0]),
        "ymin": float(lower[1]),
        "xmax": float(upper[0]),
        "ymax": float(upper[1]),
    }


def export_run_geometries_from_config(
    run_dir: Path | str,
    *,
    out_dir: Optional[Path | str] = None,
    crs: str = "EPSG:4326",
    gpkg_name: str = "run_geometry.gpkg",
    write_geojson: bool = True,
    write_csv: bool = True,
    write_json: bool = True,
) -> Dict[str, Any]:
    """
    Exports geometries from provenance/run_config.json:
      - domain extent (from claw.data lower/upper)
      - flagregions (boxes)
      - fgmax grids (boxes)
      - fgout grids (boxes)
      - gauges (points)

    Writes:
      - one GPKG with multiple layers
      - plus optional per-layer GeoJSON/CSV/JSON bundles

    Returns a dict describing what was written.
    """
    run_dir = Path(run_dir)

    if out_dir is None:
        out_dir = run_dir / "provenance" / "gis"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cfg = _load_json(_get_run_config_path(run_dir))
    fdata = cfg.get("fortran_data", {})

    written: Dict[str, Any] = {"out_dir": str(out_dir), "layers": {}}

    # Build GeoDataFrames
    domain = gdf_from_bboxes([_domain_bbox_from_claw_kv(fdata["claw.data"]["kv"])], crs=crs)

    flagregions = gdf_from_bboxes(
        [
            {
                **r,
                "xmin": r["spatial_region"][0],
                "xmax": r["spatial_region"][1],
                "ymin": r["spatial_region"][2],
                "ymax": r["spatial_region"][3],
            }
            for r in (fdata.get("flagregions.data", {}) or {}).get("regions", [])
            if "spatial_region" in r and len(r["spatial_region"]) >= 4
        ],
        crs=crs,
        xmin="xmin", ymin="ymin", xmax="xmax", ymax="ymax",
    )

    fgmax = gdf_from_bboxes(
        [
            {
                **g,
                "xmin": g["x1"], "ymin": g["y1"], "xmax": g["x2"], "ymax": g["y2"],
            }
            for g in (fdata.get("fgmax_grids.data", {}) or {}).get("grids", [])
        ],
        crs=crs,
        xmin="xmin", ymin="ymin", xmax="xmax", ymax="ymax",
    )

    fgout = gdf_from_bboxes(
        [
            {
                **g,
                "xmin": g["x1"], "ymin": g["y1"], "xmax": g["x2"], "ymax": g["y2"],
            }
            for g in (fdata.get("fgout_grids.data", {}) or {}).get("grids", [])
        ],
        crs=crs,
        xmin="xmin", ymin="ymin", xmax="xmax", ymax="ymax",
    )

    gauges_records = []
    # NOTE: your provenance parser currently only stores kv for gauges.data (ngauges),
    # not the gauge list. If you want gauge points from run_config, we should extend
    # provenance_tools.datafiles with a parse_gauges_data that returns the list.
    # For now: no gauges unless present in cfg.
    gauges = gdf_from_points(gauges_records, crs=crs) if gauges_records else None

    # Write a single GPKG with layers
    gpkg_path = out_dir / gpkg_name
    domain.to_file(gpkg_path, layer="domain", driver="GPKG")
    written["layers"]["domain"] = {"gpkg": f"{gpkg_path}::domain"}

    if len(flagregions):
        flagregions.to_file(gpkg_path, layer="flagregions", driver="GPKG")
        written["layers"]["flagregions"] = {"gpkg": f"{gpkg_path}::flagregions"}

    if len(fgmax):
        fgmax.to_file(gpkg_path, layer="fgmax_grids", driver="GPKG")
        written["layers"]["fgmax_grids"] = {"gpkg": f"{gpkg_path}::fgmax_grids"}

    if len(fgout):
        fgout.to_file(gpkg_path, layer="fgout_grids", driver="GPKG")
        written["layers"]["fgout_grids"] = {"gpkg": f"{gpkg_path}::fgout_grids"}

    if gauges is not None and len(gauges):
        gauges.to_file(gpkg_path, layer="gauges", driver="GPKG")
        written["layers"]["gauges"] = {"gpkg": f"{gpkg_path}::gauges"}

    # Optional per-layer bundles
    def bundle(layer_name: str, gdf: gpd.GeoDataFrame) -> None:
        base = out_dir / layer_name
        prods = write_vector_products(
            gdf,
            base,
            gpkg_layer=layer_name,
            write_gpkg=False,  # already in combined gpkg
            write_geojson=write_geojson,
            write_csv=write_csv,
            write_json=write_json,
        )
        written["layers"][layer_name].update(prods)

    bundle("domain", domain)
    if len(flagregions): bundle("flagregions", flagregions)
    if len(fgmax): bundle("fgmax_grids", fgmax)
    if len(fgout): bundle("fgout_grids", fgout)
    if gauges is not None and len(gauges): bundle("gauges", gauges)

    return written

    
