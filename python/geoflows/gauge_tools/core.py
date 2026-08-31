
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
    vertices: list[tuple[float, float]]
    npts: int | None = None
    spacing: float | None = None
    t1: float = 0.0
    t2: float = 1.0e10
    name: str | None = None
    source: str = "direct"

    def expand(self) -> list[dict[str, Any]]:
        """Expand an oriented piecewise-linear transect into gauge records.

        Every original LineString vertex is retained as a gauge location. Extra
        gauges are placed exactly on the individual line segments. Segment
        tangents/normals are geometry metadata; a gauge at an interior vertex
        is shared by the two adjacent segments during discharge integration.
        """
        if (self.npts is None) == (self.spacing is None):
            raise ValueError("Specify exactly one of npts or spacing")

        transect_id = int(self.transect_id)
        if transect_id < 0:
            raise ValueError("transect_id must be >= 0")

        vertices = [(float(p[0]), float(p[1])) for p in self.vertices]
        if len(vertices) < 2:
            raise ValueError("A transect must contain at least 2 vertices")

        segments: list[dict[str, float | int]] = []
        cumulative = 0.0
        for j, (p0, p1) in enumerate(zip(vertices[:-1], vertices[1:])):
            dx = p1[0] - p0[0]
            dy = p1[1] - p0[1]
            seg_length = math.hypot(dx, dy)
            if seg_length <= 0.0:
                raise ValueError(
                    f"Transect {transect_id} has coincident vertices at indices {j} and {j + 1}"
                )
            tx = dx / seg_length
            ty = dy / seg_length
            segments.append(
                {
                    "segment_index": j,
                    "length": seg_length,
                    "s0": cumulative,
                    "s1": cumulative + seg_length,
                    "tx": tx,
                    "ty": ty,
                    "nx": -ty,
                    "ny": tx,
                }
            )
            cumulative += seg_length

        length = cumulative
        nsegments = len(segments)

        # Number of integration intervals on each geometric segment. This
        # guarantees that every original vertex is one of the sampled gauges.
        if self.spacing is not None:
            requested_spacing = float(self.spacing)
            if requested_spacing <= 0.0:
                raise ValueError("spacing must be > 0")
            intervals = [
                max(1, int(math.ceil(float(seg["length"]) / requested_spacing)))
                for seg in segments
            ]
        else:
            npts = int(self.npts)
            if npts < len(vertices):
                raise ValueError(
                    f"npts must be >= number of vertices ({len(vertices)}) so every vertex can be sampled"
                )
            nintervals = npts - 1
            # Give every geometric segment at least one interval, then
            # distribute the remaining intervals approximately by arclength.
            intervals = [1] * nsegments
            remaining = nintervals - nsegments
            if remaining > 0:
                ideal = [remaining * float(seg["length"]) / length for seg in segments]
                extra = [int(math.floor(v)) for v in ideal]
                for j, value in enumerate(extra):
                    intervals[j] += value
                left = remaining - sum(extra)
                order = sorted(
                    range(nsegments),
                    key=lambda j: ideal[j] - extra[j],
                    reverse=True,
                )
                for j in order[:left]:
                    intervals[j] += 1

        total_npts = 1 + sum(intervals)
        if total_npts > 1000:
            raise ValueError("Transect exceeds maximum allowed 1000 points")

        # Store compact segment metadata once conceptually. It is repeated in
        # the in-memory records only so GaugeSet can reconstruct the canonical
        # geometry without maintaining a second parallel data structure.
        segment_metadata = [dict(seg) for seg in segments]
        records: list[dict[str, Any]] = []
        k = 0

        for j, (seg, nint) in enumerate(zip(segments, intervals)):
            p0 = vertices[j]
            p1 = vertices[j + 1]
            dx = p1[0] - p0[0]
            dy = p1[1] - p0[1]
            seg_length = float(seg["length"])
            actual_ds = seg_length / nint

            # The first segment includes its first endpoint. Later segments
            # start at local index 1 so a shared GIS vertex becomes one gauge.
            local_start = 0 if j == 0 else 1
            for m in range(local_start, nint + 1):
                frac = m / nint
                x = p0[0] + frac * dx
                y = p0[1] + frac * dy
                distance_along = float(seg["s0"]) + frac * seg_length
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
                        "spacing": actual_ds,
                        "segment_index": j,
                        "tx": float(seg["tx"]),
                        "ty": float(seg["ty"]),
                        "nx": float(seg["nx"]),
                        "ny": float(seg["ny"]),
                        "source": self.source,
                        "transect_name": self.name,
                        "x0": vertices[0][0],
                        "y0": vertices[0][1],
                        "x1": vertices[-1][0],
                        "y1": vertices[-1][1],
                        "vertices": vertices,
                        "segments": segment_metadata,
                        "segment_nintervals": list(intervals),
                        "nvertices": len(vertices),
                    }
                )
                k += 1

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
        vertices=[p0, p1],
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

    def add_points_from_csv(self, path):
        """
        Read point gauges from a CSV file and add them to the GaugeSet.

        The CSV file must contain at least:

            x,y

        and one of:

            fid
            id
            gaugeno

        Optional columns:

            name
            t1
            t2

        Column order does not matter.

        Example CSV:

            fid,name,x,y
            1,outlet,634500.0,5378200.0
            2,left_bank,634520.0,5378250.0
        """

        path = Path(path)

        with path.open("r", newline="") as f:
            reader = csv.DictReader(f)

            if reader.fieldnames is None:
                raise ValueError(f"{path} has no header row")

            fields = {f.strip().lower(): f for f in reader.fieldnames}

            # detect gauge id column
            id_col = None
            for candidate in ("fid", "id", "gaugeno"):
                if candidate in fields:
                    id_col = fields[candidate]
                    break

            if id_col is None:
                raise ValueError(
                    f"{path} must contain a gauge id column: fid, id, or gaugeno"
                )

            # detect x,y
            if "x" not in fields or "y" not in fields:
                raise ValueError(f"{path} must contain columns x and y")

            x_col = fields["x"]
            y_col = fields["y"]

            name_col = fields.get("name")
            t1_col = fields.get("t1")
            t2_col = fields.get("t2")

            for row in reader:
                gaugeno = int(row[id_col])
                x = float(row[x_col])
                y = float(row[y_col])

                name = row[name_col] if name_col else None

                t1 = float(row[t1_col]) if t1_col and row[t1_col] else 0.0
                t2 = float(row[t2_col]) if t2_col and row[t2_col] else 1e10

                self.add(
                    point(
                        gaugeno,
                        x,
                        y,
                        t1=t1,
                        t2=t2,
                        name=name,
                    )
                )

    def add_points_from_gpkg(
        self,
        path: str | Path,
        *,
        layer: str = "gaugepoints",
        default_t1: float = 0.0,
        default_t2: float = 1.0e10,
    ) -> None:
        """
        Read point gauges directly from a GeoPackage layer and add them.

        The GeoPackage geometry is authoritative: x/y are read from each
        Point geometry rather than from coordinate attributes.

        Required attribute
        ------------------
        One of:
            gaugeno
            fid
            id

        Optional attributes
        -------------------
            name, t1, t2
        """
        try:
            import geopandas as gpd
        except ImportError as exc:
            raise ImportError(
                "add_points_from_gpkg requires geopandas"
            ) from exc

        path = Path(path)

        # Preserve the underlying GeoPackage feature IDs when possible.
        # This supports legacy gauge layers where the gauge number was the
        # GeoPackage FID rather than a separate attribute column.
        try:
            gdf = gpd.read_file(path, layer=layer, fid_as_index=True)
            fid_from_index = True
        except (TypeError, ValueError):
            gdf = gpd.read_file(path, layer=layer)
            fid_from_index = False

        if gdf.empty:
            raise ValueError(f"No features found in {path}, layer={layer!r}")

        fields = {str(col).strip().lower(): col for col in gdf.columns}

        id_col = None
        for candidate in ("gaugeno", "fid", "id"):
            if candidate in fields:
                id_col = fields[candidate]
                break

        if id_col is None and not fid_from_index:
            raise ValueError(
                f"{path}, layer={layer!r} must contain one of these gauge "
                "number columns: gaugeno, fid, or id, or expose GeoPackage FIDs"
            )

        name_col = fields.get("name")
        t1_col = fields.get("t1")
        t2_col = fields.get("t2")

        seen_ids: set[int] = set()

        for irow, row in gdf.iterrows():
            try:
                if id_col is not None:
                    gaugeno = int(row[id_col])
                else:
                    gaugeno = int(irow)
            except Exception as exc:
                source = id_col if id_col is not None else "GeoPackage FID"
                raise ValueError(
                    f"{path}, layer={layer!r}, feature {irow}: "
                    f"could not parse gauge number from {source!r}"
                ) from exc

            if gaugeno in seen_ids:
                raise ValueError(
                    f"Duplicate gaugeno={gaugeno} in {path}, layer={layer!r}"
                )
            seen_ids.add(gaugeno)

            geom = row.geometry
            if geom is None or geom.is_empty:
                raise ValueError(
                    f"{path}, layer={layer!r}, gaugeno={gaugeno}: "
                    "geometry is empty"
                )

            if geom.geom_type != "Point":
                raise ValueError(
                    f"{path}, layer={layer!r}, gaugeno={gaugeno}: "
                    f"expected Point geometry, got {geom.geom_type}"
                )

            name = None
            if name_col is not None:
                value = row[name_col]
                if value is not None and str(value).strip() not in ("", "nan"):
                    name = str(value).strip()

            row_t1 = row[t1_col] if t1_col is not None else None
            row_t2 = row[t2_col] if t2_col is not None else None

            t1 = (
                default_t1
                if row_t1 is None or str(row_t1).strip() in ("", "nan")
                else float(row_t1)
            )
            t2 = (
                default_t2
                if row_t2 is None or str(row_t2).strip() in ("", "nan")
                else float(row_t2)
            )

            self.add(
                point(
                    gaugeno,
                    float(geom.x),
                    float(geom.y),
                    t1=t1,
                    t2=t2,
                    name=name,
                )
            )

    def add_transects_from_gpkg(
        self,
        path: str | Path,
        *,
        layer: str = "transects",
        spacing: float | dict[int, float] | None = None,
        npts: int | dict[int, int] | None = None,
        default_t1: float = 0.0,
        default_t2: float = 1.0e10,
    ) -> None:
        """
        Read transects directly from a GeoPackage line layer and add them.

        The GeoPackage is treated as the canonical transect definition:
        endpoint coordinates are read from the LineString geometry, not from
        any x0/y0/x1/y1 or x1/y1/x2/y2 attribute columns.

        Specify exactly one of `spacing` or `npts`. Each may be either:
        - a scalar applied to all transects, or
        - a dict keyed by transect_id.

        Required attribute
        ------------------
            transect_id

        Optional attributes
        -------------------
            name, t1, t2

        Geometry
        --------
        Each feature must be an oriented LineString with at least two vertices.
        All vertices are retained, and line direction matters.

        Notes
        -----
        - Every original LineString vertex is always included.
        - Additional gauges lie exactly on individual LineString segments.
        - If `spacing` is used, actual segment spacing may be slightly smaller.
        - Transect gauge numbers use:
            gaugeno = transect_id * 1000 + point_index
        """
        if (spacing is None) == (npts is None):
            raise ValueError("Specify exactly one of spacing or npts")

        try:
            import geopandas as gpd
        except ImportError as exc:
            raise ImportError(
                "add_transects_from_gpkg requires geopandas"
            ) from exc

        path = Path(path)
        gdf = gpd.read_file(path, layer=layer)

        if gdf.empty:
            raise ValueError(f"No features found in {path}, layer={layer!r}")

        # Attribute lookup is case-insensitive.
        fields = {str(col).strip().lower(): col for col in gdf.columns}

        transect_id_col = fields.get("transect_id")

        if transect_id_col is None:
            raise ValueError(
                f"{path}, layer={layer!r} must contain a 'transect_id' column"
            )

        name_col = fields.get("name")
        t1_col = fields.get("t1")
        t2_col = fields.get("t2")

        seen_ids: set[int] = set()

        for irow, row in gdf.iterrows():
            try:
                transect_id = int(row[transect_id_col])
            except Exception as exc:
                raise ValueError(
                    f"{path}, layer={layer!r}, feature {irow}: could not "
                    f"parse transect id from {transect_id_col!r}"
                ) from exc

            if transect_id in seen_ids:
                raise ValueError(
                    f"Duplicate transect_id={transect_id} in "
                    f"{path}, layer={layer!r}"
                )
            seen_ids.add(transect_id)

            geom = row.geometry
            if geom is None or geom.is_empty:
                raise ValueError(
                    f"{path}, layer={layer!r}, transect_id={transect_id}: "
                    "geometry is empty"
                )
            if geom.geom_type != "LineString":
                raise ValueError(
                    f"{path}, layer={layer!r}, transect_id={transect_id}: "
                    f"expected LineString geometry, got {geom.geom_type}"
                )

            coords = list(geom.coords)
            if len(coords) < 2:
                raise ValueError(
                    f"{path}, layer={layer!r}, transect_id={transect_id}: "
                    f"expected at least 2 LineString vertices, found {len(coords)}"
                )

            vertices = [(float(c[0]), float(c[1])) for c in coords]

            name = None
            if name_col is not None:
                value = row[name_col]
                if value is not None and str(value).strip() not in ("", "nan"):
                    name = str(value).strip()

            row_t1 = row[t1_col] if t1_col is not None else None
            row_t2 = row[t2_col] if t2_col is not None else None

            t1 = (
                default_t1
                if row_t1 is None or str(row_t1).strip() in ("", "nan")
                else float(row_t1)
            )
            t2 = (
                default_t2
                if row_t2 is None or str(row_t2).strip() in ("", "nan")
                else float(row_t2)
            )

            if spacing is not None:
                this_spacing = _resolve_sampling_value(
                    spacing, transect_id, "spacing"
                )
                spec = _TransectSpec(
                    transect_id=transect_id,
                    vertices=vertices,
                    spacing=float(this_spacing),
                    t1=t1,
                    t2=t2,
                    name=name,
                    source=f"gpkg:{path}:{layer}",
                )
            else:
                this_npts = _resolve_sampling_value(
                    npts, transect_id, "npts"
                )
                spec = _TransectSpec(
                    transect_id=transect_id,
                    vertices=vertices,
                    npts=int(this_npts),
                    t1=t1,
                    t2=t2,
                    name=name,
                    source=f"gpkg:{path}:{layer}",
                )

            self.add(spec)

    def add_transects_from_csv(
        self,
        path: str | Path,
        *,
        spacing: float | dict[int, float] | None = None,
        npts: int | dict[int, int] | None = None,
        default_t1: float = 0.0,
        default_t2: float = 1.0e10,
    ) -> None:
        """
        Read transects from a CSV file and add them.

        Specify exactly one of `spacing` or `npts`. Each may be either:
        - a scalar applied to all transects, or
        - a dict keyed by transect_id.

        Accepted CSV columns
        --------------------
        Required:
            one of:
                transect_id
                fid
                id

            and either:
                x0, y0, x1, y1
            or:
                x1, y1, x2, y2

        Optional:
            name, t1, t2

        Notes
        -----
        - Column order does not matter.
        - Header names are matched case-insensitively and with whitespace stripped.
        - Every original LineString vertex is always included.
        - Additional gauges lie exactly on individual LineString segments.
        - If `spacing` is used, actual segment spacing may be slightly smaller.
        - Transect gauge numbers use:
            gaugeno = transect_id * 1000 + point_index
        """
        if (spacing is None) == (npts is None):
            raise ValueError("Specify exactly one of spacing or npts")

        path = Path(path)

        # utf-8-sig handles Excel/QGIS BOM cleanly if present
        with path.open("r", newline="", encoding="utf-8-sig") as fobj:
            reader = csv.DictReader(fobj)

            if reader.fieldnames is None:
                raise ValueError(f"{path} has no header row")

            # Map normalized field name -> original field name
            fields = {f.strip().lower(): f for f in reader.fieldnames if f is not None}

            # transect id column
            transect_id_col = None
            for candidate in ("transect_id", "fid", "id"):
                if candidate in fields:
                    transect_id_col = fields[candidate]
                    break

            if transect_id_col is None:
                raise ValueError(
                    f"{path} must contain one of these id columns: "
                    "transect_id, fid, or id"
                )

            # endpoint columns: either x0,y0,x1,y1 or x1,y1,x2,y2
            if all(k in fields for k in ("x0", "y0", "x1", "y1")):
                p0x_col = fields["x0"]
                p0y_col = fields["y0"]
                p1x_col = fields["x1"]
                p1y_col = fields["y1"]
            elif all(k in fields for k in ("x1", "y1", "x2", "y2")):
                p0x_col = fields["x1"]
                p0y_col = fields["y1"]
                p1x_col = fields["x2"]
                p1y_col = fields["y2"]
            else:
                raise ValueError(
                    f"{path} must contain either x0,y0,x1,y1 or x1,y1,x2,y2"
                )

            name_col = fields.get("name")
            t1_col = fields.get("t1")
            t2_col = fields.get("t2")

            for irow, row in enumerate(reader, start=2):  # header is row 1
                # Strip whitespace from all string values
                clean = {}
                for k, v in row.items():
                    if isinstance(v, str):
                        clean[k] = v.strip()
                    else:
                        clean[k] = v

                try:
                    transect_id = int(clean[transect_id_col])
                except Exception as exc:
                    raise ValueError(
                        f"{path}, row {irow}: could not parse transect id from "
                        f"column {transect_id_col!r} with value {clean.get(transect_id_col)!r}"
                    ) from exc

                try:
                    p0 = (float(clean[p0x_col]), float(clean[p0y_col]))
                    p1 = (float(clean[p1x_col]), float(clean[p1y_col]))
                except Exception as exc:
                    raise ValueError(
                        f"{path}, row {irow}: could not parse transect coordinates. "
                        f"Using columns "
                        f"{p0x_col!r},{p0y_col!r},{p1x_col!r},{p1y_col!r} with values "
                        f"{clean.get(p0x_col)!r}, {clean.get(p0y_col)!r}, "
                        f"{clean.get(p1x_col)!r}, {clean.get(p1y_col)!r}"
                    ) from exc

                name = clean.get(name_col) if name_col else None
                if name == "":
                    name = None

                row_t1 = clean.get(t1_col) if t1_col else None
                row_t2 = clean.get(t2_col) if t2_col else None

                t1 = default_t1 if row_t1 in (None, "") else float(row_t1)
                t2 = default_t2 if row_t2 in (None, "") else float(row_t2)

                if spacing is not None:
                    this_spacing = _resolve_sampling_value(
                        spacing, transect_id, "spacing"
                    )
                    spec = _TransectSpec(
                        transect_id=transect_id,
                        vertices=[p0, p1],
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
                        vertices=[p0, p1],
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
            vertices = first.get("vertices")
            if vertices is None:
                # Backward-compatible fallback for records created by older code.
                vertices = [(first.get("x0"), first.get("y0")),
                            (first.get("x1"), first.get("y1"))]
            coords = [[float(x), float(y)] for x, y in vertices]

            features.append(
                {
                    "transect_id": tid,
                    "name": first.get("transect_name"),
                    "source": first.get("source"),
                    "t1": first.get("t1"),
                    "t2": first.get("t2"),
                    "length": first.get("length"),
                    "nvertices": len(coords),
                    "npts": len(rows),
                    "segment_nintervals": json.dumps(first.get("segment_nintervals")),
                    "x0": coords[0][0],
                    "y0": coords[0][1],
                    "x1": coords[-1][0],
                    "y1": coords[-1][1],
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