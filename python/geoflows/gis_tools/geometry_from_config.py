from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import geopandas as gpd
import json
import math

from shapely.geometry import LineString
from .writers import gdf_from_bboxes, gdf_from_points


def _get_run_config_path(run_dir: Path, run_config_relpath: str = "provenance/run_config.json") -> Path:
    p = run_dir / run_config_relpath

    if not p.is_file():
        raise FileNotFoundError(f"Missing {p}")
    return p


def _load_json(path: Path) -> Dict[str, Any]:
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


TRANSECT_GAUGE_BASE = 1000


def _classify_gauge_records(
    raw_gauges: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Classify gauges using the geoflows transect numbering convention:

        gaugeno = transect_id * 1000 + point_index

    Ordinary point gauges are assumed to have gaugeno < 1000.
    """
    records: List[Dict[str, Any]] = []

    for row in raw_gauges:
        gaugeno = int(row["gaugeno"])

        record: Dict[str, Any] = {
            "gaugeno": gaugeno,
            "x": float(row["x"]),
            "y": float(row["y"]),
            "t1": float(row.get("t1", 0.0)),
            "t2": float(row.get("t2", 1.0e10)),
        }

        if gaugeno >= TRANSECT_GAUGE_BASE:
            record.update(
                {
                    "kind": "transect_point",
                    "transect_id": gaugeno // TRANSECT_GAUGE_BASE,
                    "point_index": gaugeno % TRANSECT_GAUGE_BASE,
                }
            )
        else:
            record.update(
                {
                    "kind": "point",
                    "transect_id": None,
                    "point_index": None,
                }
            )

        records.append(record)

    return records


def _gdf_from_transect_gauges(
    gauge_records: List[Dict[str, Any]],
    *,
    crs: str,
) -> gpd.GeoDataFrame:
    """
    Reconstruct transect LineStrings from ordered transect gauge points.
    """
    grouped: Dict[int, List[Dict[str, Any]]] = {}

    for record in gauge_records:
        transect_id = record.get("transect_id")

        if transect_id is None:
            continue

        grouped.setdefault(int(transect_id), []).append(record)

    rows: List[Dict[str, Any]] = []

    for transect_id in sorted(grouped):
        points = sorted(
            grouped[transect_id],
            key=lambda record: int(record["point_index"]),
        )

        point_indices = [
            int(record["point_index"])
            for record in points
        ]

        expected = list(
            range(
                point_indices[0],
                point_indices[0] + len(point_indices),
            )
        )

        if point_indices != expected:
            raise ValueError(
                f"Transect {transect_id} has noncontiguous point indices: "
                f"{point_indices[:10]}"
                f"{'...' if len(point_indices) > 10 else ''}"
            )

        coordinates = [
            (float(record["x"]), float(record["y"]))
            for record in points
        ]

        if len(coordinates) < 2:
            # A single point cannot form a LineString.
            continue

        x0, y0 = coordinates[0]
        x1, y1 = coordinates[-1]

        line = LineString(coordinates)
        length = float(line.length)

        dx = x1 - x0
        dy = y1 - y0
        endpoint_distance = math.hypot(dx, dy)

        if endpoint_distance > 0.0:
            tx = dx / endpoint_distance
            ty = dy / endpoint_distance
            nx = -ty
            ny = tx
        else:
            tx = 0.0
            ty = 0.0
            nx = 0.0
            ny = 0.0

        spacing = length / (len(coordinates) - 1)

        rows.append(
            {
                "transect_id": transect_id,
                "npts": len(points),
                "first_gaugeno": int(points[0]["gaugeno"]),
                "last_gaugeno": int(points[-1]["gaugeno"]),
                "first_point_index": point_indices[0],
                "last_point_index": point_indices[-1],
                "t1": min(float(record["t1"]) for record in points),
                "t2": max(float(record["t2"]) for record in points),
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
                "length": length,
                "spacing": spacing,
                "tx": tx,
                "ty": ty,
                "nx": nx,
                "ny": ny,
                "geometry": line,
            }
        )

    if not rows:
        return gpd.GeoDataFrame(
            [],
            geometry=[],
            crs=crs,
        )

    return gpd.GeoDataFrame(
        rows,
        geometry="geometry",
        crs=crs,
    )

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
      - transects (lines reconstructed from transect gauge points)

    Writes:
      - one GPKG with multiple layers
      - plus optional per-layer GeoJSON/CSV/JSON bundles

    Returns a dict describing what was written.
    """
    run_dir = Path(run_dir)

    if out_dir is None:
        out_dir = run_dir / "geometry"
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

    raw_gauges = (
        (fdata.get("gauges.data", {}) or {}).get("gauges", [])
    )

    gauges_records = _classify_gauge_records(raw_gauges)

    gauges = (
        gdf_from_points(gauges_records, crs=crs)
        if gauges_records
        else gpd.GeoDataFrame([], geometry=[], crs=crs)
    )

    transects = _gdf_from_transect_gauges(
        gauges_records,
        crs=crs,
    )

    layers: Dict[str, gpd.GeoDataFrame] = {
        "domain": domain,
        "flagregions": flagregions,
        "fgmax_grids": fgmax,
        "fgout_grids": fgout,
        "gauges": gauges,
        "transects": transects,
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
    bundle("transects", transects)

    return written
