from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, box

import re
import datetime


_RE_COMPLETE = re.compile(r"^_output_(?P<runid>.+)_COMPLETE$")

# ----------------------------
# Helpers
# ----------------------------

def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text())


def _safe_float(x: Any) -> Optional[float]:
    try:
        return float(x)
    except Exception:
        return None


def _safe_int(x: Any) -> Optional[int]:
    try:
        return int(x)
    except Exception:
        try:
            return int(float(x))
        except Exception:
            return None


def _rect_derived_fields(x1: float, y1: float, x2: float, y2: float, nx: Optional[int], ny: Optional[int]) -> Dict[str, Any]:
    width = x2 - x1
    height = y2 - y1
    out: Dict[str, Any] = {
        "xmin": x1,
        "ymin": y1,
        "xmax": x2,
        "ymax": y2,
        "width": width,
        "height": height,
        "area": width * height,
    }
    if nx and nx > 0:
        out["dx"] = width / nx
    else:
        out["dx"] = None
    if ny and ny > 0:
        out["dy"] = height / ny
    else:
        out["dy"] = None
    if nx and ny and nx > 0 and ny > 0:
        out["npoints"] = int(nx) * int(ny)
    else:
        out["npoints"] = None
    return out


def _infer_crs_from_run_config(run_config: Dict[str, Any], fallback: str) -> str:
    """
    If geoclaw.data includes coordinate_system, use that as a hint.
    - coordinate_system == 2 => lat/lon => EPSG:4326
    Otherwise return fallback (often EPSG:32610 for your UTM runs).
    """
    try:
        geoclaw = run_config["fortran_data"]["geoclaw.data"]["kv"]
        cs = geoclaw.get("coordinate_system", None)
        if cs == 2:
            return "EPSG:4326"
    except Exception:
        pass
    return fallback


# ----------------------------
# Build layers
# ----------------------------

def build_run_geometry_layers(
    run_dir: Path,
    *,
    run_config_relpath: str = "provenance/run_config.json",
    crs: str = "EPSG:32610",
) -> Dict[str, gpd.GeoDataFrame]:
    """
    Build GeoDataFrames for:
      - domain (1 polygon)
      - flagregions (N polygons)
      - fgmax_grids (N polygons)
      - fgout_grids (N polygons)
      - gauges (N points)

    Reads geometry source from provenance/run_config.json.
    """
    run_dir = Path(run_dir)
    run_config_path = run_dir / run_config_relpath
    if not run_config_path.is_file():
        raise FileNotFoundError(f"Missing run_config.json: {run_config_path}")

    rc = _read_json(run_config_path)
    crs_use = _infer_crs_from_run_config(rc, fallback=crs)

    fd = rc.get("fortran_data", {})

    # ---- domain from claw.data lower/upper ----
    domain_gdf = gpd.GeoDataFrame([], geometry=[], crs=crs_use)
    claw_kv = (fd.get("claw.data", {}) or {}).get("kv", {}) or {}
    lower = claw_kv.get("lower", None)
    upper = claw_kv.get("upper", None)
    num_cells = claw_kv.get("num_cells", None)

    if isinstance(lower, list) and isinstance(upper, list) and len(lower) >= 2 and len(upper) >= 2:
        x1, y1 = float(lower[0]), float(lower[1])
        x2, y2 = float(upper[0]), float(upper[1])
        nx = int(num_cells[0]) if isinstance(num_cells, list) and len(num_cells) >= 2 else None
        ny = int(num_cells[1]) if isinstance(num_cells, list) and len(num_cells) >= 2 else None
        rec = {"name": "domain"}
        rec.update(_rect_derived_fields(x1, y1, x2, y2, nx=nx, ny=ny))
        domain_gdf = gpd.GeoDataFrame([rec], geometry=[box(x1, y1, x2, y2)], crs=crs_use)

    # ---- flagregions ----
    flag_gdf = gpd.GeoDataFrame([], geometry=[], crs=crs_use)
    fr = fd.get("flagregions.data", {}) or {}
    regions = fr.get("regions", []) or []
    if isinstance(regions, list) and regions:
        rows = []
        geoms = []
        for r in regions:
            sr = r.get("spatial_region", None)
            if not (isinstance(sr, list) and len(sr) >= 4):
                continue
            xmin, xmax, ymin, ymax = map(float, sr[:4])
            row = dict(r)
            row.update(_rect_derived_fields(xmin, ymin, xmax, ymax, nx=None, ny=None))
            geoms.append(box(xmin, ymin, xmax, ymax))
            rows.append(row)
        if rows:
            flag_gdf = gpd.GeoDataFrame(rows, geometry=geoms, crs=crs_use)

    # ---- fgmax_grids ----
    fgmax_gdf = gpd.GeoDataFrame([], geometry=[], crs=crs_use)
    fgmax = fd.get("fgmax_grids.data", {}) or {}
    fgmax_grids = fgmax.get("grids", []) or []
    if isinstance(fgmax_grids, list) and fgmax_grids:
        rows = []
        geoms = []
        for g in fgmax_grids:
            x1 = _safe_float(g.get("x1"))
            y1 = _safe_float(g.get("y1"))
            x2 = _safe_float(g.get("x2"))
            y2 = _safe_float(g.get("y2"))
            nx = _safe_int(g.get("nx"))
            ny = _safe_int(g.get("ny"))
            if None in (x1, y1, x2, y2):
                continue
            row = dict(g)
            row.update(_rect_derived_fields(x1, y1, x2, y2, nx=nx, ny=ny))
            geoms.append(box(x1, y1, x2, y2))
            rows.append(row)
        if rows:
            fgmax_gdf = gpd.GeoDataFrame(rows, geometry=geoms, crs=crs_use)

    # ---- fgout_grids ----
    fgout_gdf = gpd.GeoDataFrame([], geometry=[], crs=crs_use)
    fgout = fd.get("fgout_grids.data", {}) or {}
    fgout_grids = fgout.get("grids", []) or []
    if isinstance(fgout_grids, list) and fgout_grids:
        rows = []
        geoms = []
        for g in fgout_grids:
            x1 = _safe_float(g.get("x1"))
            y1 = _safe_float(g.get("y1"))
            x2 = _safe_float(g.get("x2"))
            y2 = _safe_float(g.get("y2"))
            nx = _safe_int(g.get("nx"))
            ny = _safe_int(g.get("ny"))
            if None in (x1, y1, x2, y2):
                continue
            row = dict(g)
            row.update(_rect_derived_fields(x1, y1, x2, y2, nx=nx, ny=ny))
            geoms.append(box(x1, y1, x2, y2))
            rows.append(row)
        if rows:
            fgout_gdf = gpd.GeoDataFrame(rows, geometry=geoms, crs=crs_use)

    # ---- gauges ----
    gauges_gdf = gpd.GeoDataFrame([], geometry=[], crs=crs_use)
    gauges = fd.get("gauges.data", {}) or {}
    # You currently only store kv.ngauges unless you later extend the parser.
    # If/when run_config includes gauge records, support either:
    #   - gauges["gauges"] = [{"id":..., "x":..., "y":..., ...}, ...]
    #   - or "points" list. For now: best-effort.
    g_list = gauges.get("gauges", None) or gauges.get("points", None) or []
    if isinstance(g_list, list) and g_list:
        rows = []
        geoms = []
        for p in g_list:
            x = _safe_float(p.get("x"))
            y = _safe_float(p.get("y"))
            if x is None or y is None:
                continue
            row = dict(p)
            row.setdefault("xmin", x)
            row.setdefault("xmax", x)
            row.setdefault("ymin", y)
            row.setdefault("ymax", y)
            geoms.append(Point(x, y))
            rows.append(row)
        if rows:
            gauges_gdf = gpd.GeoDataFrame(rows, geometry=geoms, crs=crs_use)

    return {
        "domain": domain_gdf,
        "flagregions": flag_gdf,
        "fgmax_grids": fgmax_gdf,
        "fgout_grids": fgout_gdf,
        "gauges": gauges_gdf,
    }


# ----------------------------
# Export
# ----------------------------

def export_run_geometry(
    run_dir: Path,
    *,
    sim_root: Optional[Path] = None,
    run_id: Optional[str] = None,
    crs: str = "EPSG:32610",
    run_config_relpath: str = "provenance/run_config.json",
    gpkg_name: str = "run_geometry.gpkg",
    write_geojson: bool = True,
    write_csv: bool = True,
    write_json: bool = True,
) -> Dict[str, Path]:
    """
    Export geometry layers into:

        sim_root/postproc/geometry/<run_id>/

    Behavior:
      - If run_id is provided → use it.
      - Otherwise infer run_id from run_dir.name
      - If sim_root not provided → use run_dir.parent

    Returns dict of created file paths.
    """

    run_dir = Path(run_dir).resolve()

    if not run_dir.exists():
        raise FileNotFoundError(f"run_dir does not exist: {run_dir}")

    # ----------------------------
    # Determine run_id
    # ----------------------------
    if run_id is None:
        run_id = infer_run_id_from_run_dir(run_dir)


    # ----------------------------
    # Determine simulation root
    # ----------------------------
    if sim_root is None:
        # Assume run_dir lives inside simulation directory
        # e.g. sim/_output_..._COMPLETE
        sim_root = run_dir.parent

    sim_root = Path(sim_root).resolve()

    # ----------------------------
    # Final output directory
    # ----------------------------
    out_dir = sim_root / "postproc" / "geometry" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # ----------------------------
    # Build geometry layers
    # ----------------------------
    layers = build_run_geometry_layers(
        run_dir,
        run_config_relpath=run_config_relpath,
        crs=crs,
    )

    created: Dict[str, Path] = {}
    gpkg_path = out_dir / gpkg_name

    # Overwrite gpkg cleanly
    if gpkg_path.exists():
        gpkg_path.unlink()

    # Write layers into single GeoPackage
    for layer_name, gdf in layers.items():
        if gdf is None or gdf.empty:
            continue
        gdf.to_file(gpkg_path, layer=layer_name, driver="GPKG")

    created["gpkg"] = gpkg_path

    # ----------------------------
    # Sidecar exports
    # ----------------------------
    for layer_name, gdf in layers.items():
        if gdf is None or gdf.empty:
            continue

        # GeoJSON
        if write_geojson:
            p = out_dir / f"{layer_name}.geojson"
            gdf.to_file(p, driver="GeoJSON")
            created[f"{layer_name}.geojson"] = p

        # CSV + JSON (attributes only)
        df = gdf.drop(columns="geometry").copy()
        df["geometry_wkt"] = gdf.geometry.apply(
            lambda geom: geom.wkt if geom is not None else None
        )

        if write_csv:
            p = out_dir / f"{layer_name}.csv"
            df.to_csv(p, index=False)
            created[f"{layer_name}.csv"] = p

        if write_json:
            p = out_dir / f"{layer_name}.json"
            p.write_text(json.dumps(df.to_dict(orient="records"), indent=2) + "\n")
            created[f"{layer_name}.json"] = p

    return created


def infer_run_id_from_run_dir(run_dir: Path) -> str:
    """
    If run_dir.name matches _output_<runid>_COMPLETE -> return <runid>.
    Else return temp_<YYYY-MM-DD>_UTC-<HHMM>.
    """
    name = Path(run_dir).name
    m = _RE_COMPLETE.match(name)
    if m:
        return m.group("runid")

    # Fallback: "temp" id with UTC date/time (HHMM)
    now = datetime.datetime.utcnow()
    return now.strftime("temp_%Y-%m-%d_UTC-%H%M")
