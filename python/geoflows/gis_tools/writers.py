from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, box


def _as_path(p: Any) -> Path:
    return p if isinstance(p, Path) else Path(str(p))


def gdf_from_points(
    records: Sequence[Dict[str, Any]],
    *,
    x_field: str = "x",
    y_field: str = "y",
    crs: str = "EPSG:4326",
    drop_xy_from_props: bool = False,
) -> gpd.GeoDataFrame:
    geoms: List[Point] = []
    props: List[Dict[str, Any]] = []
    for r in records:
        x = float(r[x_field])
        y = float(r[y_field])
        geoms.append(Point(x, y))
        if drop_xy_from_props:
            props.append({k: v for k, v in r.items() if k not in (x_field, y_field)})
        else:
            props.append(dict(r))
    return gpd.GeoDataFrame(props, geometry=geoms, crs=crs)


def gdf_from_bboxes(
    records: Sequence[Dict[str, Any]],
    *,
    xmin: str = "xmin",
    ymin: str = "ymin",
    xmax: str = "xmax",
    ymax: str = "ymax",
    crs: str = "EPSG:4326",
    keep_bbox_fields: bool = True,
) -> gpd.GeoDataFrame:
    geoms = []
    props = []
    for r in records:
        x1 = float(r[xmin]); y1 = float(r[ymin])
        x2 = float(r[xmax]); y2 = float(r[ymax])
        geoms.append(box(x1, y1, x2, y2))
        if keep_bbox_fields:
            props.append(dict(r))
        else:
            props.append({k: v for k, v in r.items() if k not in (xmin, ymin, xmax, ymax)})
    return gpd.GeoDataFrame(props, geometry=geoms, crs=crs)


def write_vector_products(
    gdf: gpd.GeoDataFrame,
    out_base: Path | str,
    *,
    gpkg_layer: str,
    write_gpkg: bool = True,
    write_geojson: bool = True,
    write_csv: bool = True,
    write_json: bool = True,
) -> Dict[str, str]:
    """
    Write a standard bundle of vector products:
      - <out_base>.gpkg (layer=gpkg_layer)
      - <out_base>.geojson
      - <out_base>.csv (attributes only)
      - <out_base>.json (flat list, attributes only)

    Returns dict of product paths (as strings).
    """
    out_base = _as_path(out_base)
    out_base.parent.mkdir(parents=True, exist_ok=True)

    products: Dict[str, str] = {}

    if write_geojson:
        geojson_path = out_base.with_suffix(".geojson")
        gdf.to_file(geojson_path, driver="GeoJSON")
        products["geojson"] = str(geojson_path)

    if write_gpkg:
        gpkg_path = out_base.with_suffix(".gpkg")
        gdf.to_file(gpkg_path, layer=gpkg_layer, driver="GPKG")
        products["gpkg"] = str(gpkg_path)

    # attribute-only
    attrs = gdf.drop(columns="geometry", errors="ignore").copy()

    if write_csv:
        csv_path = out_base.with_suffix(".csv")
        attrs.to_csv(csv_path, index=False)
        products["csv"] = str(csv_path)

    if write_json:
        json_path = out_base.with_suffix(".json")
        json_path.write_text(json.dumps(attrs.to_dict(orient="records"), indent=2) + "\n")
        products["json"] = str(json_path)

    return products


def read_json_records(path: Path | str) -> List[Dict[str, Any]]:
    path = _as_path(path)
    data = json.loads(path.read_text())
    if isinstance(data, dict) and data.get("type") == "FeatureCollection":
        # geojson featurecollection -> properties + geometry handled elsewhere
        raise ValueError("Got a GeoJSON FeatureCollection; use geopandas.read_file instead.")
    if not isinstance(data, list):
        raise ValueError(f"Expected a list of dict records in JSON, got {type(data)}")
    return data


def read_csv_records(path: Path | str) -> List[Dict[str, Any]]:
    path = _as_path(path)
    df = pd.read_csv(path)
    return df.to_dict(orient="records")
