from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import geopandas as gpd
import json


from .writers import gdf_from_bboxes, gdf_from_points, write_vector_products


def _get_run_config_path(run_dir: Path, run_config_relpath: str = "provenance/run_config.json") -> Path:
    p = run_dir / run_config_relpath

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
      - gauges (points)   [likely empty until provenance captures gauge points]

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

    # --- Build GeoDataFrames ---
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
            {**g, "xmin": g["x1"], "ymin": g["y1"], "xmax": g["x2"], "ymax": g["y2"]}
            for g in (fdata.get("fgmax_grids.data", {}) or {}).get("grids", [])
            if all(k in g for k in ("x1", "y1", "x2", "y2"))
        ],
        crs=crs,
        xmin="xmin", ymin="ymin", xmax="xmax", ymax="ymax",
    )

    fgout = gdf_from_bboxes(
        [
            {**g, "xmin": g["x1"], "ymin": g["y1"], "xmax": g["x2"], "ymax": g["y2"]}
            for g in (fdata.get("fgout_grids.data", {}) or {}).get("grids", [])
            if all(k in g for k in ("x1", "y1", "x2", "y2"))
        ],
        crs=crs,
        xmin="xmin", ymin="ymin", xmax="xmax", ymax="ymax",
    )

    gauges_records = []
    gauges = gdf_from_points(gauges_records, crs=crs) if gauges_records else gpd.GeoDataFrame([], geometry=[], crs=crs)

    layers: Dict[str, gpd.GeoDataFrame] = {
        "domain": domain,
        "flagregions": flagregions,
        "fgmax_grids": fgmax,
        "fgout_grids": fgout,
        "gauges": gauges,
    }

    # --- Write combined gpkg ---
    gpkg_path = out_dir / gpkg_name
    if gpkg_path.exists():
        gpkg_path.unlink()

    for layer_name, gdf in layers.items():
        if gdf is None or gdf.empty:
            continue
        gdf.to_file(gpkg_path, layer=layer_name, driver="GPKG")
        written["layers"][layer_name] = {"gpkg": f"{gpkg_path}::{layer_name}"}

    written["gpkg"] = str(gpkg_path)

    # --- Sidecars ---
    def bundle(layer_name: str, gdf: gpd.GeoDataFrame) -> None:
        if gdf is None or gdf.empty:
            return

        base = out_dir / layer_name

        # GeoJSON
        if write_geojson:
            p = base.with_suffix(".geojson")
            gdf.to_file(p, driver="GeoJSON")
            written["layers"][layer_name]["geojson"] = str(p)

        # attributes-only + geometry_wkt for human-readable csv/json
        attrs = gdf.drop(columns="geometry", errors="ignore").copy()
        attrs["geometry_wkt"] = gdf.geometry.apply(lambda geom: geom.wkt if geom is not None else None)

        if write_csv:
            p = base.with_suffix(".csv")
            attrs.to_csv(p, index=False)
            written["layers"][layer_name]["csv"] = str(p)

        if write_json:
            p = base.with_suffix(".json")
            p.write_text(json.dumps(attrs.to_dict(orient="records"), indent=2) + "\n")
            written["layers"][layer_name]["json"] = str(p)

    # domain always bundled
    bundle("domain", domain)
    bundle("flagregions", flagregions)
    bundle("fgmax_grids", fgmax)
    bundle("fgout_grids", fgout)
    bundle("gauges", gauges)

    return written
