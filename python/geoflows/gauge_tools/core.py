
---

```python
"""
Core tools for defining point gauges and transects of gauges.

Typical usage in setrun.py
--------------------------

    from geoflows.gauge_tools import GaugeSet, point, transect

    gset = GaugeSet()

    gset.add(point(1, 634500.0, 5378200.0, name="outlet"))

    gset.add(
        transect(
            transect_id=42,
            p0=(634000.0, 5378000.0),
            p1=(635000.0, 5378000.0),
            spacing=25.0,
            name="cross_valley",
        )
    )

    rundata.gaugedata.gauges = gset.to_clawpack_gauges()

See README.md in this package for fuller usage.
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def encode_transect_gaugeno(transect_id: int, point_index: int) -> int:
    transect_id = int(transect_id)
    point_index = int(point_index)

    if transect_id < 0:
        raise ValueError("transect_id must be >= 0")
    if not (0 <= point_index <= 999):
        raise ValueError("point_index must be in [0, 999]")

    return transect_id * 1000 + point_index


def decode_transect_gaugeno(gaugeno: int) -> tuple[int, int]:
    gaugeno = int(gaugeno)
    if gaugeno < 0:
        raise ValueError("gaugeno must be >= 0")
    return gaugeno // 1000, gaugeno % 1000


def _resolve_sampling_value(
    value: int | float | dict[int, int] | dict[int, float],
    transect_id: int,
    value_name: str,
) -> int | float:
    if isinstance(value, dict):
        if transect_id not in value:
            raise ValueError(
                f"{value_name} dict does not contain transect_id={transect_id}"
            )
        return value[transect_id]
    return value


@dataclass
class _PointSpec:
    gaugeno: int
    x: float
    y: float
    t1: float = 0.0
    t2: float = 1.0e10
    name: str | None = None

    def expand(self) -> list[dict[str, Any]]:
        return [
            {
                "gaugeno": int(self.gaugeno),
                "x": float(self.x),
                "y": float(self.y),
                "t1": float(self.t1),
                "t2": float(self.t2),
                "kind": "point",
                "name": self.name,
                "transect_id": None,
                "point_index": None,
                "distance_along": None,
                "length": None,
                "spacing": None,
                "tx": None,
                "ty": None,
                "nx": None,
                "ny": None,
                "source": "direct",
            }
        ]


@dataclass
class _TransectSpec:
    transect_id: int
    p0: tuple[float, float]
    p1: tuple[float, float]
    npts: int | None = None
    spacing: float | None = None
    t1: float = 0.0
    t2: float = 1.0e10
    name: str | None = None
    source: str = "direct"

    def expand(self) -> list[dict[str, Any]]:
        if (self.npts is None) == (self.spacing is None):
            raise ValueError("Specify exactly one of npts or spacing")

        transect_id = int(self.transect_id)
        if transect_id < 0:
            raise ValueError("transect_id must be >= 0")

        x0, y0 = self.p0
        x1, y1 = self.p1
        x0 = float(x0)
        y0 = float(y0)
        x1 = float(x1)
        y1 = float(y1)

        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)

        if self.spacing is not None:
            spacing = float(self.spacing)
            if spacing <= 0.0:
                raise ValueError("spacing must be > 0")

            if length == 0.0:
                npts = 1
            else:
                nseg = int(math.ceil(length / spacing))
                nseg = max(1, nseg)
                npts = nseg + 1
        else:
            npts = int(self.npts)
            if npts <= 0:
                raise ValueError("npts must be >= 1")

        if npts > 1000:
            raise ValueError("Transect exceeds maximum allowed 1000 points")

        if npts == 1:
            ds = 0.0
            tx = 0.0
            ty = 0.0
            nx = 0.0
            ny = 0.0
        else:
            ds = 0.0 if npts == 1 else length / (npts - 1)
            if length > 0.0:
                tx = dx / length
                ty = dy / length
                nx = -ty
                ny = tx
            else:
                tx = 0.0
                ty = 0.0
                nx = 0.0
                ny = 0.0

        records: list[dict[str, Any]] = []

        for k in range(npts):
            sfrac = 0.0 if npts == 1 else k / (npts - 1)
            x = x0 + sfrac * dx
            y = y0 + sfrac * dy
            distance_along = sfrac * length
            gaugeno = encode_transect_gaugeno(transect_id, k)

            pt_name = None if self.name is None else f"{self.name}_{k:03d}"

            records.append(
                {
                    "gaugeno": gaugeno,
                    "x": x,
                    "y": y,
                    "t1": float(self.t1),
                    "t2": float(self.t2),
                    "kind": "transect_point",
                    "name": pt_name,
                    "transect_id": transect_id,
                    "point_index": k,
                    "distance_along": distance_along,
                    "length": length,
                    "spacing": ds,
                    "tx": tx,
                    "ty": ty,
                    "nx": nx,
                    "ny": ny,
                    "source": self.source,
                    "transect_name": self.name,
                    "x0": x0,
                    "y0": y0,
                    "x1": x1,
                    "y1": y1,
                }
            )

        return records


def point(
    gaugeno: int,
    x: float,
    y: float,
    t1: float = 0.0,
    t2: float = 1.0e10,
    name: str | None = None,
) -> _PointSpec:
    return _PointSpec(
        gaugeno=int(gaugeno),
        x=float(x),
        y=float(y),
        t1=float(t1),
        t2=float(t2),
        name=name,
    )


def transect(
    transect_id: int,
    p0: tuple[float, float],
    p1: tuple[float, float],
    *,
    npts: int | None = None,
    spacing: float | None = None,
    t1: float = 0.0,
    t2: float = 1.0e10,
    name: str | None = None,
) -> _TransectSpec:
    return _TransectSpec(
        transect_id=int(transect_id),
        p0=p0,
        p1=p1,
        npts=npts,
        spacing=spacing,
        t1=float(t1),
        t2=float(t2),
        name=name,
        source="direct",
    )


class GaugeSet:
    def __init__(self) -> None:
        self._records: list[dict[str, Any]] = []

    def add(self, item: _PointSpec | _TransectSpec) -> None:
        new_records = item.expand()
        existing = {rec["gaugeno"] for rec in self._records}

        for rec in new_records:
            g = rec["gaugeno"]
            if g in existing:
                raise ValueError(f"Duplicate gauge number: {g}")
            existing.add(g)

        self._records.extend(new_records)

    def add_transects_from_csv(
        self,
        path: str | Path,
        *,
        spacing: float | dict[int, float] | None = None,
        npts: int | dict[int, int] | None = None,
        default_t1: float = 0.0,
        default_t2: float = 1.0e10,
    ) -> None:
        if (spacing is None) == (npts is None):
            raise ValueError("Specify exactly one of spacing or npts")

        path = Path(path)

        with path.open("r", newline="") as fobj:
            reader = csv.DictReader(fobj)

            required = {"transect_id", "x0", "y0", "x1", "y1"}
            missing = required - set(reader.fieldnames or [])
            if missing:
                raise ValueError(
                    f"CSV file is missing required columns: {sorted(missing)}"
                )

            for row in reader:
                transect_id = int(row["transect_id"])

                name = row.get("name")
                if name is not None:
                    name = name.strip() or None

                row_t1 = row.get("t1")
                row_t2 = row.get("t2")

                t1 = default_t1 if row_t1 in (None, "") else float(row_t1)
                t2 = default_t2 if row_t2 in (None, "") else float(row_t2)

                p0 = (float(row["x0"]), float(row["y0"]))
                p1 = (float(row["x1"]), float(row["y1"]))

                if spacing is not None:
                    this_spacing = _resolve_sampling_value(
                        spacing, transect_id, "spacing"
                    )
                    spec = _TransectSpec(
                        transect_id=transect_id,
                        p0=p0,
                        p1=p1,
                        spacing=float(this_spacing),
                        t1=t1,
                        t2=t2,
                        name=name,
                        source=f"csv:{path}",
                    )
                else:
                    this_npts = _resolve_sampling_value(npts, transect_id, "npts")
                    spec = _TransectSpec(
                        transect_id=transect_id,
                        p0=p0,
                        p1=p1,
                        npts=int(this_npts),
                        t1=t1,
                        t2=t2,
                        name=name,
                        source=f"csv:{path}",
                    )

                self.add(spec)

    def to_clawpack_gauges(self) -> list[list[float]]:
        return [
            [rec["gaugeno"], rec["x"], rec["y"], rec["t1"], rec["t2"]]
            for rec in sorted(self._records, key=lambda r: r["gaugeno"])
        ]

    def to_metadata(self) -> list[dict[str, Any]]:
        return [dict(rec) for rec in sorted(self._records, key=lambda r: r["gaugeno"])]

    def _transect_feature_records(self) -> list[dict[str, Any]]:
        grouped: dict[int, list[dict[str, Any]]] = {}

        for rec in self._records:
            tid = rec.get("transect_id")
            if tid is None:
                continue
            grouped.setdefault(tid, []).append(rec)

        features: list[dict[str, Any]] = []

        for tid in sorted(grouped):
            rows = sorted(grouped[tid], key=lambda r: r["point_index"])
            first = rows[0]
            coords = [[r["x"], r["y"]] for r in rows]

            features.append(
                {
                    "transect_id": tid,
                    "name": first.get("transect_name"),
                    "source": first.get("source"),
                    "t1": first.get("t1"),
                    "t2": first.get("t2"),
                    "length": first.get("length"),
                    "spacing": first.get("spacing"),
                    "npts": len(rows),
                    "x0": first.get("x0"),
                    "y0": first.get("y0"),
                    "x1": first.get("x1"),
                    "y1": first.get("y1"),
                    "tx": first.get("tx"),
                    "ty": first.get("ty"),
                    "nx": first.get("nx"),
                    "ny": first.get("ny"),
                    "coordinates": coords,
                }
            )

        return features

    def write_transects_geojson(
        self,
        path: str | Path,
        *,
        crs: str | None = None,
    ) -> Path:
        path = Path(path)
        features = []

        for rec in self._transect_feature_records():
            props = dict(rec)
            coords = props.pop("coordinates")

            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": coords,
                    },
                    "properties": props,
                }
            )

        collection: dict[str, Any] = {
            "type": "FeatureCollection",
            "features": features,
        }

        if crs is not None:
            collection["crs"] = {
                "type": "name",
                "properties": {"name": crs},
            }

        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fobj:
            json.dump(collection, fobj, indent=2)

        return path

    def write_transects_gpkg(
        self,
        path: str | Path,
        *,
        layer: str = "transects",
        crs: str | None = None,
    ) -> Path:
        try:
            import geopandas as gpd
            from shapely.geometry import LineString
        except ImportError as exc:
            raise ImportError(
                "write_transects_gpkg requires geopandas and shapely"
            ) from exc

        path = Path(path)
        rows = []

        for rec in self._transect_feature_records():
            props = dict(rec)
            coords = props.pop("coordinates")
            props["geometry"] = LineString(coords)
            rows.append(props)

        gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=crs)
        path.parent.mkdir(parents=True, exist_ok=True)
        gdf.to_file(path, layer=layer, driver="GPKG")
        return path

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self):
        for rec in sorted(self._records, key=lambda r: r["gaugeno"]):
            yield rec