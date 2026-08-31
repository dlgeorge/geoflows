"""
geoflows.gauge_tools.discharge

Compute discharge through a transect from raw D-Claw / GeoClaw gauge files.

Intended workflow
-----------------
1. In setrun.py, define gauges/transects with geoflows.gauge_tools.
2. Optionally export transect geometry, e.g.:

       gset.write_transects_geojson("input/transects.geojson", crs="EPSG:32610")

   or

       gset.write_transects_gpkg("input/transects.gpkg", layer="transects", crs="EPSG:32610")

3. Run D-Claw / GeoClaw so that raw gauge files are written to _output, such as:

       gauge42000.txt
       gauge42001.txt
       gauge42002.txt
       ...

4. Compute transect discharge products:

       from geoflows.gauge_tools.discharge import write_transect_discharge

       write_transect_discharge(
           outdir="_output",
           transect_id=42,
           transects_path="input/transects.geojson",
           outfile="postproc/transect_42_discharge.txt",
       )

What this computes
------------------
For each gauge on a transect, this script computes

    qn = hu * nx + hv * ny

where (nx, ny) is the unit normal of the LineString segment containing the
integration interval. Each segment normal follows the oriented LineString.

It also computes solid discharge density using hm = q(4):

    un = (hu * nx + hv * ny) / h
    qn_solid = hm * un

with qn_solid = 0 wherever h <= hmin.

The script then integrates these quantities along the transect using the
trapezoidal rule over the sampled gauge points, producing:

- discharge
- cumulative discharge
- solid discharge
- cumulative solid discharge

Gauge numbering convention
--------------------------
This script assumes transect gauges use

    gaugeno = transect_id * 1000 + point_index

with point_index in [0, 999].

Important note about gauge file column layout
---------------------------------------------
Default zero-based column indices used here are:

    time_col = 2
    h_col    = 3
    hu_col   = 4
    hv_col   = 5
    hm_col   = 6

This corresponds to a common raw format like:

    gaugeno, level, time, q1, q2, q3, q4, ...

with
    q1 = h
    q2 = hu
    q3 = hv
    q4 = hm

If your raw gauge files use a different layout, override these column indices.

Main public functions
---------------------
- compute_transect_discharge(...)
    Returns arrays and metadata in memory

- write_transect_discharge(...)
    Computes products and writes a text file

Dependencies
------------
Required:
- numpy

Optional:
- geopandas + shapely for reading GPKG transect layers
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


GAUGE_FILE_RE = re.compile(r"gauge(\d+)\.txt$")


@dataclass
class TransectSegment:
    index: int
    p0: tuple[float, float]
    p1: tuple[float, float]
    length: float
    tx: float
    ty: float
    nx: float
    ny: float


@dataclass
class TransectGeometry:
    transect_id: int
    name: str | None
    vertices: list[tuple[float, float]]
    segments: list[TransectSegment]
    length: float
    npts: int | None = None
    spacing: float | None = None
    segment_nintervals: list[int] | None = None
    source: str | None = None


def _make_transect_geometry(
    transect_id: int,
    name: str | None,
    coords,
    *,
    npts: int | None = None,
    spacing: float | None = None,
    segment_nintervals: list[int] | None = None,
    source: str | None = None,
) -> TransectGeometry:
    vertices = [(float(c[0]), float(c[1])) for c in coords]
    if len(vertices) < 2:
        raise ValueError(f"Transect {transect_id} has fewer than 2 coordinates")

    segments: list[TransectSegment] = []
    total_length = 0.0
    for j, (p0, p1) in enumerate(zip(vertices[:-1], vertices[1:])):
        dx = p1[0] - p0[0]
        dy = p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length <= 0.0:
            raise ValueError(
                f"Transect {transect_id} has coincident vertices at indices {j} and {j + 1}"
            )
        tx = dx / length
        ty = dy / length
        segments.append(
            TransectSegment(j, p0, p1, length, tx, ty, -ty, tx)
        )
        total_length += length

    return TransectGeometry(
        transect_id=int(transect_id),
        name=name,
        vertices=vertices,
        segments=segments,
        length=total_length,
        npts=npts,
        spacing=spacing,
        segment_nintervals=segment_nintervals,
        source=source,
    )


def decode_transect_gaugeno(gaugeno: int) -> tuple[int, int]:
    """Decode gaugeno -> (transect_id, point_index)."""
    gaugeno = int(gaugeno)
    if gaugeno < 0:
        raise ValueError("gaugeno must be >= 0")
    return gaugeno // 1000, gaugeno % 1000


def _read_geojson_transect(
    transects_path: str | Path,
    transect_id: int,
) -> TransectGeometry:
    """Read one oriented LineString transect from a GeoJSON file."""
    transects_path = Path(transects_path)
    with transects_path.open("r", encoding="utf-8") as fobj:
        gj = json.load(fobj)

    for feat in gj.get("features", []):
        props = feat.get("properties", {})
        tid = props.get("transect_id")
        if tid is None or int(tid) != int(transect_id):
            continue
        geom = feat.get("geometry", {})
        if geom.get("type") != "LineString":
            raise ValueError(f"Transect {transect_id} is not a LineString")
        raw_counts = props.get("segment_nintervals")
        if isinstance(raw_counts, str):
            raw_counts = json.loads(raw_counts)
        return _make_transect_geometry(
            int(tid), props.get("name"), geom.get("coordinates", []),
            npts=None if props.get("npts") is None else int(props["npts"]),
            spacing=None if props.get("spacing") is None else float(props["spacing"]),
            segment_nintervals=None if raw_counts is None else [int(v) for v in raw_counts],
            source=f"geojson:{transects_path}",
        )
    raise ValueError(f"Transect {transect_id} not found in {transects_path}")


def _read_gpkg_transect(
    transects_path: str | Path,
    transect_id: int,
    *,
    layer: str = "transects",
) -> TransectGeometry:
    """Read one oriented LineString transect from a GPKG file."""
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError("_read_gpkg_transect requires geopandas") from exc

    transects_path = Path(transects_path)
    gdf = gpd.read_file(transects_path, layer=layer)
    if "transect_id" not in gdf.columns:
        raise ValueError(f"{transects_path} layer={layer!r} lacks required column 'transect_id'")
    rows = gdf[gdf["transect_id"].astype(int) == int(transect_id)]
    if len(rows) == 0:
        raise ValueError(f"Transect {transect_id} not found in {transects_path}, layer={layer!r}")
    if len(rows) > 1:
        raise ValueError(f"Multiple features found for transect_id={transect_id} in {transects_path}")

    row = rows.iloc[0]
    geom = row.geometry
    if geom is None or geom.is_empty or geom.geom_type != "LineString":
        raise ValueError(f"Transect {transect_id} must have nonempty LineString geometry")

    def _get(name: str, default: Any = None) -> Any:
        value = row[name] if name in row.index else default
        if value is None or str(value).strip() in ("", "nan"):
            return default
        return value

    raw_counts = _get("segment_nintervals")
    if isinstance(raw_counts, str):
        raw_counts = json.loads(raw_counts)
    return _make_transect_geometry(
        int(row["transect_id"]), _get("name"), list(geom.coords),
        npts=None if _get("npts") is None else int(_get("npts")),
        spacing=None if _get("spacing") is None else float(_get("spacing")),
        segment_nintervals=None if raw_counts is None else [int(v) for v in raw_counts],
        source=f"gpkg:{transects_path}:{layer}",
    )


def read_transect_geometry(
    transects_path: str | Path,
    transect_id: int,
    *,
    layer: str = "transects",
) -> TransectGeometry:
    """Read one transect from a GeoJSON or GPKG transect layer."""
    transects_path = Path(transects_path)
    suffix = transects_path.suffix.lower()

    if suffix in {".geojson", ".json"}:
        return _read_geojson_transect(transects_path, transect_id)
    if suffix == ".gpkg":
        return _read_gpkg_transect(transects_path, transect_id, layer=layer)

    raise ValueError(
        f"Unsupported transects_path suffix {suffix!r}; expected .geojson/.json or .gpkg"
    )


def find_transect_gauge_files(
    outdir: str | Path,
    transect_id: int,
) -> list[tuple[int, Path]]:
    """
    Find raw gauge files belonging to one transect.

    Returns
    -------
    list of (point_index, path)
        Sorted by point_index.
    """
    outdir = Path(outdir)
    matches: list[tuple[int, Path]] = []

    for path in sorted(outdir.glob("gauge*.txt")):
        m = GAUGE_FILE_RE.match(path.name)
        if not m:
            continue

        gaugeno = int(m.group(1))
        tid, idx = decode_transect_gaugeno(gaugeno)
        if tid == int(transect_id):
            matches.append((idx, path))

    matches.sort(key=lambda item: item[0])
    return matches


def read_gauge_file(
    path: str | Path,
    *,
    time_col: int = 2,
    h_col: int = 3,
    hu_col: int = 4,
    hv_col: int = 5,
    hm_col: int = 6,
) -> dict[str, np.ndarray]:
    """
    Read one raw gauge file.

    Parameters
    ----------
    path
        Path to raw gauge file.
    time_col, h_col, hu_col, hv_col, hm_col
        Zero-based column indices in the numeric part of the file.

    Returns
    -------
    dict
        Keys: time, h, hu, hv, hm
    """
    path = Path(path)
    arr = np.loadtxt(path, comments="#")

    if arr.ndim == 1:
        arr = arr.reshape(1, -1)

    ncol = arr.shape[1]
    needed = [time_col, h_col, hu_col, hv_col, hm_col]
    if any(col >= ncol for col in needed):
        raise ValueError(
            f"{path} has {ncol} numeric columns, but requested columns {needed}"
        )

    return {
        "time": arr[:, time_col].astype(float),
        "h": arr[:, h_col].astype(float),
        "hu": arr[:, hu_col].astype(float),
        "hv": arr[:, hv_col].astype(float),
        "hm": arr[:, hm_col].astype(float),
    }


def _interp_to_common_times(
    traces: list[dict[str, np.ndarray]],
    keys: tuple[str, ...],
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """
    Interpolate multiple trace arrays onto a common time grid.

    Parameters
    ----------
    traces
        List of trace dicts, each containing 'time' and the requested keys.
    keys
        Names of array entries to interpolate.

    Returns
    -------
    common_t
        Common time grid over the overlap interval.
    mats
        Dict mapping each key to an array of shape (ng, nt).
    """
    if not traces:
        raise ValueError("No traces provided")

    tmins = [tr["time"][0] for tr in traces]
    tmaxs = [tr["time"][-1] for tr in traces]
    t0 = max(tmins)
    t1 = min(tmaxs)

    if t1 < t0:
        raise ValueError("Gauge time ranges do not overlap")

    all_times = np.unique(
        np.concatenate(
            [tr["time"][(tr["time"] >= t0) & (tr["time"] <= t1)] for tr in traces]
        )
    )

    if all_times.size == 0:
        raise ValueError("No common time samples found in overlap interval")

    mats: dict[str, np.ndarray] = {}
    for key in keys:
        mat = np.empty((len(traces), all_times.size), dtype=float)
        for i, tr in enumerate(traces):
            mat[i, :] = np.interp(all_times, tr["time"], tr[key])
        mats[key] = mat

    return all_times, mats


def _cumulative_time_integral(time: np.ndarray, values: np.ndarray) -> np.ndarray:
    """
    Cumulative trapezoidal integral with initial value 0.
    """
    time = np.asarray(time, dtype=float)
    values = np.asarray(values, dtype=float)

    if time.ndim != 1 or values.ndim != 1:
        raise ValueError("time and values must be 1D arrays")
    if time.size != values.size:
        raise ValueError("time and values must have the same length")

    out = np.zeros_like(values, dtype=float)
    if time.size <= 1:
        return out

    dt = np.diff(time)
    out[1:] = np.cumsum(0.5 * (values[:-1] + values[1:]) * dt)
    return out


def _segment_interval_counts(
    geometry: TransectGeometry,
    ngauges: int,
) -> list[int]:
    """Determine how many gauge intervals belong to each LineString segment."""
    nintervals = ngauges - 1
    nseg = len(geometry.segments)
    if nintervals < nseg:
        raise ValueError(
            f"{ngauges} gauges cannot sample {nseg} segments while retaining every vertex"
        )

    if geometry.segment_nintervals is not None:
        counts = list(geometry.segment_nintervals)
        if len(counts) != nseg or sum(counts) != nintervals:
            raise ValueError("Stored segment_nintervals are inconsistent with geometry/gauge count")
        return counts

    if geometry.spacing is not None:
        counts = [max(1, int(math.ceil(seg.length / geometry.spacing))) for seg in geometry.segments]
        if sum(counts) == nintervals:
            return counts

    # Canonical input GPKGs normally do not store sampling metadata. Infer the
    # interval allocation that makes segment spacings as uniform as possible,
    # subject to at least one interval per segment and the known total count.
    # This exactly recovers the common case and is deterministic. Derived
    # GaugeSet geometry can store segment_nintervals to remove any ambiguity.
    counts = [1] * nseg
    for _ in range(nintervals - nseg):
        # Split the segment whose current interval spacing is largest.
        j = max(range(nseg), key=lambda k: geometry.segments[k].length / counts[k])
        counts[j] += 1
    return counts


def _segment_point_ranges(counts: list[int]) -> list[tuple[int, int]]:
    """Inclusive gauge-index range for each segment."""
    ranges = []
    i0 = 0
    for nint in counts:
        i1 = i0 + nint
        ranges.append((i0, i1))
        i0 = i1
    return ranges


def compute_transect_discharge(
    outdir: str | Path,
    transect_id: int,
    *,
    transects_path: str | Path | None = None,
    layer: str = "transects",
    nx: float | None = None,
    ny: float | None = None,
    ds: float | None = None,
    time_col: int = 2,
    h_col: int = 3,
    hu_col: int = 4,
    hv_col: int = 5,
    hm_col: int = 6,
    hmin: float = 0.0,
    require_contiguous: bool = True,
) -> dict[str, Any]:
    """Compute bulk and solid discharge through one transect.

    With ``transects_path``, LineStrings may contain any number of vertices.
    Discharge is integrated segment-by-segment using the exact constant unit
    normal of each piecewise-linear segment. A gauge at an interior vertex is
    shared by the integrations on its two adjacent segments.

    The ``nx, ny, ds`` fallback remains for legacy straight transects.
    """
    files = find_transect_gauge_files(outdir, transect_id)
    if not files:
        raise ValueError(f"No gauge files found for transect_id={transect_id} in {outdir}")

    point_indices = [idx for idx, _ in files]
    gauge_files = [path for _, path in files]
    if require_contiguous:
        expected = list(range(point_indices[0], point_indices[0] + len(point_indices)))
        if point_indices != expected:
            raise ValueError(
                f"Gauge files for transect_id={transect_id} are not contiguous in point index: "
                f"found {point_indices[:10]}{'...' if len(point_indices) > 10 else ''}"
            )

    raw_traces = [
        read_gauge_file(path, time_col=time_col, h_col=h_col, hu_col=hu_col,
                        hv_col=hv_col, hm_col=hm_col)
        for path in gauge_files
    ]
    common_t, mats = _interp_to_common_times(raw_traces, keys=("h", "hu", "hv", "hm"))
    h = mats["h"]
    hu = mats["hu"]
    hv = mats["hv"]
    hm = mats["hm"]
    wet = h > hmin

    geometry: TransectGeometry | None = None
    qn_mat = np.zeros_like(hu)
    qn_solid_mat = np.zeros_like(hu)

    if transects_path is not None:
        geometry = read_transect_geometry(transects_path, transect_id, layer=layer)
        counts = _segment_interval_counts(geometry, len(files))
        ranges = _segment_point_ranges(counts)
        discharge = np.zeros(common_t.size, dtype=float)
        solid_discharge = np.zeros(common_t.size, dtype=float)

        # qn_mat is primarily diagnostic. At a shared vertex there are two
        # valid segment normals; the entry stored here uses the segment to the
        # right (except at the final endpoint). The integration below does not
        # rely on this convention: each segment recomputes qn with its own normal.
        for j, (seg, (i0, i1), nint) in enumerate(zip(geometry.segments, ranges, counts)):
            sl = slice(i0, i1 + 1)
            qn = hu[sl, :] * seg.nx + hv[sl, :] * seg.ny
            if hmin > 0.0:
                qn = np.where(wet[sl, :], qn, 0.0)
            un = np.zeros_like(qn)
            un[wet[sl, :]] = qn[wet[sl, :]] / h[sl, :][wet[sl, :]]
            qn_solid = np.zeros_like(qn)
            qn_solid[wet[sl, :]] = hm[sl, :][wet[sl, :]] * un[wet[sl, :]]

            ds_seg = seg.length / nint
            discharge += np.trapezoid(qn, dx=ds_seg, axis=0)
            solid_discharge += np.trapezoid(qn_solid, dx=ds_seg, axis=0)

            # Diagnostic matrices: later segment overwrites the shared vertex.
            qn_mat[sl, :] = qn
            qn_solid_mat[sl, :] = qn_solid

        ds_use: float | None = None
        nx_use: float | None = None
        ny_use: float | None = None
    else:
        if nx is None or ny is None or ds is None:
            raise ValueError(
                "If transects_path is not provided, you must provide nx, ny, and ds"
            )
        nx_use = float(nx)
        ny_use = float(ny)
        ds_use = float(ds)
        qn_mat = hu * nx_use + hv * ny_use
        if hmin > 0.0:
            qn_mat = np.where(wet, qn_mat, 0.0)
        un = np.zeros_like(qn_mat)
        un[wet] = qn_mat[wet] / h[wet]
        qn_solid_mat[wet] = hm[wet] * un[wet]
        if len(files) == 1:
            discharge = qn_mat[0, :].copy()
            solid_discharge = qn_solid_mat[0, :].copy()
        else:
            discharge = np.trapezoid(qn_mat, dx=ds_use, axis=0)
            solid_discharge = np.trapezoid(qn_solid_mat, dx=ds_use, axis=0)
        counts = None

    cumulative_discharge = _cumulative_time_integral(common_t, discharge)
    cumulative_solid_discharge = _cumulative_time_integral(common_t, solid_discharge)
    return {
        "time": common_t, "discharge": discharge,
        "cumulative_discharge": cumulative_discharge,
        "solid_discharge": solid_discharge,
        "cumulative_solid_discharge": cumulative_solid_discharge,
        "qn_matrix": qn_mat, "qn_solid_matrix": qn_solid_mat,
        "point_indices": point_indices, "gauge_files": gauge_files,
        "geometry": geometry, "segment_nintervals": counts,
        "ds": ds_use, "nx": nx_use, "ny": ny_use,
    }


def write_transect_discharge(
    outdir: str | Path,
    transect_id: int,
    *,
    transects_path: str | Path | None = None,
    layer: str = "transects",
    outfile: str | Path | None = None,
    nx: float | None = None,
    ny: float | None = None,
    ds: float | None = None,
    time_col: int = 2,
    h_col: int = 3,
    hu_col: int = 4,
    hv_col: int = 5,
    hm_col: int = 6,
    hmin: float = 0.0,
    require_contiguous: bool = True,
    header_comment: bool = True,
) -> Path:
    """
    Compute transect discharge products and write a text file.

    Output columns
    --------------
    time
    discharge
    cumulative_discharge
    solid_discharge
    cumulative_solid_discharge

    Example
    -------
        write_transect_discharge(
            outdir="_output",
            transect_id=42,
            transects_path="input/transects.geojson",
            outfile="postproc/transect_42_discharge.txt",
        )
    """
    result = compute_transect_discharge(
        outdir=outdir,
        transect_id=transect_id,
        transects_path=transects_path,
        layer=layer,
        nx=nx,
        ny=ny,
        ds=ds,
        time_col=time_col,
        h_col=h_col,
        hu_col=hu_col,
        hv_col=hv_col,
        hm_col=hm_col,
        hmin=hmin,
        require_contiguous=require_contiguous,
    )

    if outfile is None:
        outfile = Path(outdir) / f"transect_{transect_id:03d}_discharge.txt"
    else:
        outfile = Path(outfile)

    outfile.parent.mkdir(parents=True, exist_ok=True)

    with outfile.open("w", encoding="utf-8") as fobj:
        if header_comment:
            fobj.write("# Transect discharge time series\n")
            fobj.write(f"# transect_id: {transect_id}\n")
            fobj.write(f"# outdir: {Path(outdir)}\n")
            if transects_path is not None:
                fobj.write(f"# transects_path: {Path(transects_path)}\n")
                fobj.write(f"# layer: {layer}\n")
            if result["geometry"] is not None:
                geom = result["geometry"]
                fobj.write(f"# nvertices: {len(geom.vertices)}\n")
                fobj.write(f"# nsegments: {len(geom.segments)}\n")
                fobj.write(f"# length: {geom.length:.16e}\n")
                fobj.write(f"# segment_nintervals: {result['segment_nintervals']}\n")
            else:
                fobj.write(f"# nx: {result['nx']:.16e}\n")
                fobj.write(f"# ny: {result['ny']:.16e}\n")
                fobj.write(f"# ds: {result['ds']:.16e}\n")
            fobj.write(f"# ngauges: {len(result['gauge_files'])}\n")
            fobj.write(f"# hmin: {float(hmin):.16e}\n")
            fobj.write(
                "# columns: "
                "time discharge cumulative_discharge "
                "solid_discharge cumulative_solid_discharge\n"
            )

        arr = np.column_stack(
            [
                result["time"],
                result["discharge"],
                result["cumulative_discharge"],
                result["solid_discharge"],
                result["cumulative_solid_discharge"],
            ]
        )
        np.savetxt(fobj, arr, fmt="%.16e")

    return outfile