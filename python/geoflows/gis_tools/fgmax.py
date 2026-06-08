# geoflows/gis_tools/fgmax.py
"""
geoflows.gis_tools.fgmax

GeoClaw/D-Claw fgmax post-processing utilities.

This is a package-integrated version of the legacy geoflows.fgmax_tools.py.

Assumptions:
- fgmaxXXXX.txt columns: x y amr b [N max vals] [N argmax times] arrival
- Derived band max(eta) = max(h) + b

Defaults:
- "best compression" for float rasters:
    - compress="zstd", zstd_level=9
    - predictor=3 (float predictor)
    - tiled=True with 256x256 blocks
    - bigtiff="if_safer"
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Union

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling


# --------------------------------------------------------------------------------------
# GeoTIFF "best" creation defaults
# --------------------------------------------------------------------------------------

BEST_TIFF_CREATION_DEFAULTS = dict(
    compress="zstd",
    zstd_level=9,
    tiled=True,
    blockxsize=256,
    blockysize=256,
    bigtiff="if_safer",
    # predictor is set dynamically based on dtype
)


def _predictor_for_dtype(dtype) -> int:
    dt = np.dtype(dtype)
    if dt.kind == "f":
        return 3
    if dt.kind in ("i", "u"):
        return 2
    return 1


def apply_best_tiff_creation_options(profile: Dict) -> Dict:
    """
    Apply best GeoTIFF creation options to a rasterio profile.

    Sets predictor based on dtype:
      - float -> predictor 3
      - int   -> predictor 2
    """
    p = dict(profile)
    p.update(BEST_TIFF_CREATION_DEFAULTS)
    p["predictor"] = _predictor_for_dtype(p.get("dtype", "float32"))
    return p


def apply_requested_compression_options(
    profile: Dict,
    compress: Optional[str],
    zstd_level: int = 9,
    blocksize: int = 256,
) -> Dict:
    """
    Backward-compatible compression handler.
    - If compress is None: keep whatever is already in profile.
    - If compress == "zstd": keep zstd_level, predictor, tiling, etc.
    - If compress != "zstd": remove zstd_level (avoid GDAL complaints).
    Always enforces tiling and predictor consistency for the dtype.
    """
    p = dict(profile)

    if compress is not None:
        p["compress"] = str(compress).lower()

    # Ensure tiling and blocks exist (good for compression & access)
    p.setdefault("tiled", True)
    p["blockxsize"] = int(blocksize)
    p["blockysize"] = int(blocksize)

    # Ensure predictor consistent with dtype
    p["predictor"] = _predictor_for_dtype(p.get("dtype", "float32"))

    if p.get("compress") == "zstd":
        p["zstd_level"] = int(zstd_level)
    else:
        p.pop("zstd_level", None)

    # BigTIFF safeguard
    p.setdefault("bigtiff", "if_safer")

    return p


# --------------------------------------------------------------------------------------
# Metadata helpers
# --------------------------------------------------------------------------------------

def load_fgmax_metadata_json(json_path: Union[str, Path]) -> Dict[int, dict]:
    """
    Load fgmax metadata from a JSON file.
    Returns a dictionary keyed by fgno.
    """
    json_path = Path(json_path)
    with open(json_path, "r") as f:
        metadata_list = json.load(f)
    return {int(entry["fgno"]): entry for entry in metadata_list}


def create_fgmax_tag_dict(fgmeta: dict) -> Dict[str, str]:
    return {
        "fgno": str(fgmeta["fgno"]),
        "nx": str(fgmeta["nx"]),
        "ny": str(fgmeta["ny"]),
        "dx": str((fgmeta["x2"] - fgmeta["x1"]) / fgmeta["nx"]),
        "dy": str((fgmeta["y2"] - fgmeta["y1"]) / fgmeta["ny"]),
        "created_by": "geoflows.gis_tools.fgmax",
    }


# --------------------------------------------------------------------------------------
# fgmax_grids.data parsing
# --------------------------------------------------------------------------------------

def parse_fgmax_grids_data(data_path: Union[str, Path]):
    """
    Parse fgmax_grids.data and return (num_fgmax_val, grids).

    Handles headers like:
      5 =: num_fgmax_val
      1 =: num_fgmax_grids
    """
    data_path = Path(data_path)
    with open(data_path, "r") as f:
        lines = [line.rstrip("\n") for line in f]

    # Keep non-empty non-comment "data" lines
    data_lines = []
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        data_lines.append(ln)

    def first_int_on_line(ln: str):
        # take the first integer token (handles "5 =: num_fgmax_val")
        tokens = ln.split("#", 1)[0].split()
        for t in tokens:
            if re.fullmatch(r"[-+]?\d+", t):
                return int(t)
        return None

    num_fgmax_val = None
    num_fgmax_grids = None
    header_end_index = 0

    for i, ln in enumerate(data_lines):
        if "num_fgmax_val" in ln:
            v = first_int_on_line(ln)
            if v is None:
                raise ValueError(f"Could not parse num_fgmax_val from line: {ln}")
            num_fgmax_val = v
        if "num_fgmax_grids" in ln:
            v = first_int_on_line(ln)
            if v is None:
                raise ValueError(f"Could not parse num_fgmax_grids from line: {ln}")
            num_fgmax_grids = v

        if num_fgmax_val is not None and num_fgmax_grids is not None:
            header_end_index = i + 1
            break

    if num_fgmax_val is None or num_fgmax_grids is None:
        raise ValueError("Could not find 'num_fgmax_val' and 'num_fgmax_grids' in header.")

    grids = []
    i = header_end_index

    def next_value_as(type_):
        nonlocal i
        while i < len(data_lines):
            val = data_lines[i].split("#", 1)[0].strip()
            i += 1
            if val:
                return type_(val)
        raise ValueError("Unexpected end of fgmax_grids.data while reading grids.")

    for _ in range(num_fgmax_grids):
        fgno = next_value_as(int)
        tstart_max = next_value_as(float)
        tend_max = next_value_as(float)
        dt_check = next_value_as(float)
        min_level_check = next_value_as(int)
        arrival_tol = next_value_as(float)
        interp_method = next_value_as(int)
        point_style = next_value_as(int)
        nx, ny = map(int, next_value_as(str).split())
        x1, y1 = map(float, next_value_as(str).split())
        x2, y2 = map(float, next_value_as(str).split())

        grids.append(
            dict(
                fgno=fgno,
                tstart_max=tstart_max,
                tend_max=tend_max,
                dt_check=dt_check,
                min_level_check=min_level_check,
                arrival_tol=arrival_tol,
                interp_method=interp_method,
                point_style=point_style,
                nx=nx,
                ny=ny,
                x1=x1,
                y1=y1,
                x2=x2,
                y2=y2,
            )
        )

    return num_fgmax_val, grids


# --------------------------------------------------------------------------------------
# Band naming / masking
# --------------------------------------------------------------------------------------

def get_band_names(num_fgmax_val: int) -> List[str]:
    if num_fgmax_val == 1:
        return ["x", "y", "AMR Level", "b",
                "max(h)", "arg max(h)", "arrival time", "max(eta)"]
    if num_fgmax_val == 2:
        return ["x", "y", "AMR Level", "b",
                "max(h)", "max(speed)", "arg max(h)", "arg max(speed)",
                "arrival time", "max(eta)"]
    if num_fgmax_val == 5:
        return ["x", "y", "AMR Level", "b",
                "max(h)", "max(speed)", "max(momentum)", "max(momentum flux)", "min(h)",
                "arg max(h)", "arg max(speed)", "arg max(momentum)", "arg max(momentum flux)", "arg min(h)",
                "arrival time", "max(eta)"]
    raise ValueError(f"Unsupported num_fgmax_val: {num_fgmax_val}")


def apply_fgmax_wetness_strategy(
    vals: List[np.ndarray],
    band_names: List[str],
    arrival_nodata: float = -9999.0,
    mask_time_bands: bool = True,
    mask_min_h: bool = False,
) -> List[np.ndarray]:
    """
    Wetness-based nodata masking:
      - wet := max(h) > 0
      - NEVER mask: x, y, AMR Level, b
      - Mask-by-wetness: max(h), max(eta), and optionally min(h)
      - For speed/momentum/flux: mask only where never wet (0 stays valid where wet)
      - Optionally mask time-like bands where never wet
    """
    try:
        ih = band_names.index("max(h)")
    except ValueError as e:
        raise ValueError("Band 'max(h)' not found; cannot define wetness mask.") from e

    wet = vals[ih] > 0

    never_mask = {"x", "y", "AMR Level", "b"}
    wet_masked = {"max(h)", "max(eta)"}
    for nm in ["max(speed)", "max(momentum)", "max(momentum flux)"]:
        if nm in band_names:
            wet_masked.add(nm)
    if mask_min_h and "min(h)" in band_names:
        wet_masked.add("min(h)")

    time_like = set()
    if mask_time_bands:
        time_like |= {n for n in band_names if n.startswith("arg ")}
        if "arrival time" in band_names:
            time_like.add("arrival time")

    out = []
    for arr, name in zip(vals, band_names):
        if name in never_mask:
            out.append(arr)
        elif (name in wet_masked) or (name in time_like):
            out.append(np.where(wet, arr, arrival_nodata))
        else:
            out.append(arr)
    return out


# --------------------------------------------------------------------------------------
# Robust fgmax txt reader
# --------------------------------------------------------------------------------------

def read_fgmax_txt(
    txt_path: Union[str, Path],
    num_points: int,
    num_columns: int,
    nodata_fill: float = -9999.0,
    encoding: str = "utf-8",
    errors: str = "replace",
    sentinel_threshold: float = -1e20,
    max_bad_line_report: int = 10,
    *,
    verbose: bool = True,
):
    """
    Read fgmaxXXXX.txt into an array (num_points, num_columns) float32.

    Robust to:
      - non-UTF8 bytes
      - corrupted numeric tokens (/, ;, >, replacement chars, etc.)
      - huge negative sentinels like -0.99999e+99

    Strategy:
      - always produce exactly num_points rows (pads missing/bad rows with nodata_fill)
      - parse in float64, sanitize (< sentinel_threshold => nodata_fill), cast to float32
      - counts bad lines and reports a few examples
    """
    txt_path = Path(txt_path)
    if verbose:
        print(f"[fgmax] reading: {txt_path} (cols={num_columns}, rows={num_points})")

    data = np.full((num_points, num_columns), nodata_fill, dtype=np.float32)
    filled = 0
    bad_lines = 0
    bad_examples = []

    def _clean_token(tok: str) -> str:
        tok = tok.replace("(", "").replace(")", "")
        tok = re.sub(r"[^0-9eE\+\-\.]", "", tok)
        return tok

    with open(txt_path, "r", encoding=encoding, errors=errors) as f:
        for lineno, line in enumerate(f, 1):
            if filled >= num_points:
                break

            tokens = line.strip().split()
            if len(tokens) < num_columns:
                bad_lines += 1
                if len(bad_examples) < max_bad_line_report:
                    bad_examples.append((lineno, "too few columns"))
                filled += 1
                continue

            ok = True
            row = np.full((num_columns,), nodata_fill, dtype=np.float32)

            for col in range(num_columns):
                tok = _clean_token(tokens[col])
                if tok in ("", "+", "-", ".", "e", "E"):
                    ok = False
                    continue
                try:
                    row[col] = float(tok)
                except Exception:
                    ok = False

            if not ok:
                bad_lines += 1
                if len(bad_examples) < max_bad_line_report:
                    bad_examples.append((lineno, line.rstrip("\n")[:200]))

            data[filled, :] = row
            filled += 1

    if filled < num_points:
        bad_lines += (num_points - filled)
        if len(bad_examples) < max_bad_line_report:
            bad_examples.append((lineno if "lineno" in locals() else -1, "EOF before expected rows"))

    data = np.where(data < sentinel_threshold, nodata_fill, data)

    if bad_lines and verbose:
        print(f"[fgmax] warning: {bad_lines} / {num_points} rows malformed/incomplete -> nodata")
        for ex in bad_examples:
            print(f"[fgmax]   bad row example: line {ex[0]}: {ex[1]}")

    return data.astype(np.float32)

def read_fgmax_maxh_arrival_txt(
    txt_path: Union[str, Path],
    num_points: int,
    num_columns: int,
    num_fgmax_val: int,
    nodata_fill: float = -9999.0,
    encoding: str = "utf-8",
    errors: str = "replace",
    sentinel_threshold: float = -1e20,
    *,
    verbose: bool = True,
):
    txt_path = Path(txt_path)
    if verbose:
        print(f"[fgmax] reading selected bands: {txt_path} (max(h), arrival time)")

    maxh = np.full((num_points,), nodata_fill, dtype=np.float32)
    arrival = np.full((num_points,), nodata_fill, dtype=np.float32)

    maxh_col = 4
    arrival_col = num_columns - 1

    def _clean_token(tok: str) -> str:
        tok = tok.replace("(", "").replace(")", "")
        tok = re.sub(r"[^0-9eE\+\-\.]", "", tok)
        return tok

    filled = 0
    bad_lines = 0

    with open(txt_path, "r", encoding=encoding, errors=errors) as f:
        for lineno, line in enumerate(f, 1):
            if filled >= num_points:
                break

            tokens = line.strip().split()
            if len(tokens) < num_columns:
                bad_lines += 1
                filled += 1
                continue

            try:
                mh = float(_clean_token(tokens[maxh_col]))
                at = float(_clean_token(tokens[arrival_col]))
            except Exception:
                bad_lines += 1
                filled += 1
                continue

            if mh < sentinel_threshold:
                mh = nodata_fill
            if at < sentinel_threshold:
                at = nodata_fill

            maxh[filled] = mh
            arrival[filled] = at
            filled += 1

    if filled < num_points:
        bad_lines += num_points - filled

    if bad_lines and verbose:
        print(f"[fgmax] warning: {bad_lines} / {num_points} rows malformed/incomplete -> nodata")

    return maxh, arrival


def sanitize_for_float32(arr: np.ndarray, fill_val: float) -> np.ndarray:
    arr = np.where(arr < -1e20, fill_val, arr)
    return np.clip(arr, np.finfo(np.float32).min, np.finfo(np.float32).max)


# --------------------------------------------------------------------------------------
# Main writer: multi-band fgmax GeoTIFFs
# --------------------------------------------------------------------------------------


from pathlib import Path
from typing import List, Optional, Union

def make_all_fgmax_geotiffs(
    data_dir: Union[str, Path],
    out_dir: Union[str, Path] = ".",
    arrival_nodata: float = -9999.0,
    output_crs: str = "EPSG:4326",
    compress: str = "zstd",  # backward compatible
    json_metadata_path: Optional[Union[str, Path]] = None,
    rundate: Optional[str] = None,
    mask_by_wetness: bool = True,
    mask_time_bands: bool = True,
    mask_min_h: bool = False,
    blocksize: int = 256,
    zstd_level: int = 9,
    selected_band_names: Optional[List[str]] = None,
    *,
    verbose: bool = True,
) -> List[Path]:
    """
    Create multi-band fgmax GeoTIFFs from fgmaxXXXX.txt files.

    Backward-compat:
      - compress is accepted. If you pass "deflate"/"lzw" it will use that.
      - Best default is "zstd" + predictor + tiling.

    Returns
    -------
    written : list[pathlib.Path]
        Paths to GeoTIFFs written.
    """
    import datetime
    import numpy as np
    import rasterio
    from rasterio.crs import CRS
    from rasterio.transform import from_bounds

    data_dir = Path(data_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    written: List[Path] = []

    metadata_by_fgno = load_fgmax_metadata_json(json_metadata_path) if json_metadata_path else None

    if rundate is None:
        fgmax_file = data_dir / "fgmax_grids.data"
        rundate = datetime.datetime.fromtimestamp(fgmax_file.stat().st_mtime).strftime("%Y-%m-%d")

    num_fgmax_val, grids = parse_fgmax_grids_data(data_dir / "fgmax_grids.data")
    band_names = get_band_names(num_fgmax_val)

    for grid in grids:
        fgno = int(grid["fgno"])
        nx, ny = int(grid["nx"]), int(grid["ny"])
        num_points = nx * ny

        txt_path = data_dir / f"fgmax{fgno:04d}.txt"
        if not txt_path.exists():
            if verbose:
                print(f"[fgmax] warning: missing {txt_path}, skipping")
            continue

        # fgmax text columns: x y amr b [N max vals] [N argmax times] arrival
        num_columns = 4 + 2 * num_fgmax_val + 1
        if selected_band_names is not None:
            if set(selected_band_names) != {"max(h)", "arrival time"}:
                raise NotImplementedError(
                    "selected_band_names currently only supports ['max(h)', 'arrival time']"
                )

            maxh_1d, arrival_1d = read_fgmax_maxh_arrival_txt(
                txt_path,
                num_points,
                num_columns,
                num_fgmax_val,
                nodata_fill=arrival_nodata,
                verbose=verbose,
            )

            maxh = maxh_1d.reshape(ny, nx)
            arrival = arrival_1d.reshape(ny, nx)

            arrival = np.where(arrival < 0, arrival_nodata, arrival)

            vals = [
                np.flipud(maxh),
                np.flipud(arrival),
            ]
            out_band_names = ["max(h)", "arrival time"]

            if mask_by_wetness:
                wet = vals[0] > 0
                vals = [
                    np.where(wet, vals[0], arrival_nodata),
                    np.where(wet, vals[1], arrival_nodata),
                ]

            transform = from_bounds(grid["x1"], grid["y1"], grid["x2"], grid["y2"], nx, ny)

            profile = dict(
                driver="GTiff",
                height=ny,
                width=nx,
                count=len(vals),
                dtype="float32",
                crs=CRS.from_string(output_crs),
                transform=transform,
                nodata=arrival_nodata,
            )

            profile = apply_best_tiff_creation_options(profile)
            profile = apply_requested_compression_options(
                profile,
                compress=compress,
                zstd_level=zstd_level,
                blocksize=blocksize,
            )

            tif_name = f"fgmax{fgno:04d}_{rundate}.tif" if rundate else f"fgmax{fgno:04d}.tif"
            tif_path = out_dir / tif_name

            with rasterio.open(tif_path, "w", **profile) as dst:
                for bi, arr in enumerate(vals, start=1):
                    arr2 = sanitize_for_float32(arr, arrival_nodata).astype(np.float32, copy=False)
                    dst.write(arr2, bi)
                    dst.set_band_description(bi, out_band_names[bi - 1])

                if metadata_by_fgno and fgno in metadata_by_fgno:
                    tags = {k: str(v) for k, v in metadata_by_fgno[fgno].items()}
                else:
                    tags = create_fgmax_tag_dict(grid)

                tags["rundate"] = rundate
                tags["selected_bands_only"] = "true"

                for k in ["compress", "zstd_level", "predictor", "tiled", "blockxsize", "blockysize", "bigtiff"]:
                    if k in profile:
                        tags[k] = str(profile[k])

                dst.update_tags(**tags)

            written.append(tif_path)

            if verbose:
                print(f"[fgmax] saved {tif_path} ({len(vals)} selected bands)")

            continue

        raw = read_fgmax_txt(
            txt_path,
            num_points,
            num_columns,
            nodata_fill=arrival_nodata,
            verbose=verbose,
        )

        x = raw[:, 0].reshape(ny, nx)
        y = raw[:, 1].reshape(ny, nx)
        amr = raw[:, 2].reshape(ny, nx)
        B = raw[:, 3].reshape(ny, nx)
        arrival = raw[:, -1].reshape(ny, nx)

        vals: List[np.ndarray] = [x, y, amr, B]
        for i in range(num_fgmax_val):
            vals.append(raw[:, 4 + i].reshape(ny, nx))  # max values
        for i in range(num_fgmax_val):
            vals.append(raw[:, 4 + num_fgmax_val + i].reshape(ny, nx))  # arg max times
        vals.append(arrival)  # arrival time

        # Derived max(eta) = max(h) + B (max(h) is first max value at vals[4])
        eta = vals[4] + B
        vals.append(eta)

        # Arrival sentinel mask: arrival < 0 => nodata
        vals[-2] = np.where(arrival < 0, arrival_nodata, arrival)

        # Flip to match raster orientation
        vals = [np.flipud(arr) for arr in vals]

        if mask_by_wetness:
            vals = apply_fgmax_wetness_strategy(
                vals,
                band_names,
                arrival_nodata=arrival_nodata,
                mask_time_bands=mask_time_bands,
                mask_min_h=mask_min_h,
            )

        transform = from_bounds(grid["x1"], grid["y1"], grid["x2"], grid["y2"], nx, ny)

        profile = dict(
            driver="GTiff",
            height=ny,
            width=nx,
            count=len(vals),
            dtype="float32",
            crs=CRS.from_string(output_crs),
            transform=transform,
            nodata=arrival_nodata,
        )

        # Best defaults, then honor requested compression (backward compatible)
        profile = apply_best_tiff_creation_options(profile)
        profile = apply_requested_compression_options(
            profile,
            compress=compress,
            zstd_level=zstd_level,
            blocksize=blocksize,
        )

        tif_name = f"fgmax{fgno:04d}_{rundate}.tif" if rundate else f"fgmax{fgno:04d}.tif"
        tif_path = out_dir / tif_name

        with rasterio.open(tif_path, "w", **profile) as dst:
            for bi, arr in enumerate(vals, start=1):
                arr2 = sanitize_for_float32(arr, arrival_nodata).astype(np.float32, copy=False)
                dst.write(arr2, bi)
                dst.set_band_description(bi, band_names[bi - 1])

            if metadata_by_fgno and fgno in metadata_by_fgno:
                tags = {k: str(v) for k, v in metadata_by_fgno[fgno].items()}
            else:
                tags = create_fgmax_tag_dict(grid)

            tags["rundate"] = rundate
            # write creation options to tags (nice provenance)
            for k in ["compress", "zstd_level", "predictor", "tiled", "blockxsize", "blockysize", "bigtiff"]:
                if k in profile:
                    tags[k] = str(profile[k])

            dst.update_tags(**tags)

        written.append(tif_path)

        if verbose:
            print(f"[fgmax] saved {tif_path} ({len(vals)} bands)")

    return written


# --------------------------------------------------------------------------------------
# Single-band helpers (consistent best compression by default)
# --------------------------------------------------------------------------------------

def extract_single_band(
    input_tif: Union[str, Path],
    output_tif: Union[str, Path],
    band_index: int,
    force_best_compression: bool = True,
    compress: Optional[str] = None,
    zstd_level: int = 9,
    blocksize: int = 256,
) -> None:
    """
    Extract a single band (1-based) from a multiband GeoTIFF.
    If force_best_compression=True, output written with best options (unless compress overrides).
    """
    input_tif = Path(input_tif)
    output_tif = Path(output_tif)

    with rasterio.open(input_tif) as src:
        band_data = src.read(band_index)
        profile = src.profile.copy()
        profile.update(count=1, dtype=band_data.dtype, nodata=src.nodata)

        if force_best_compression:
            profile = apply_best_tiff_creation_options(profile)

        if compress is not None:
            profile = apply_requested_compression_options(
                profile, compress=compress, zstd_level=zstd_level, blocksize=blocksize
            )

        with rasterio.open(output_tif, "w", **profile) as dst:
            dst.write(band_data, 1)
            dst.update_tags(**src.tags())
            desc = src.descriptions[band_index - 1] if src.descriptions else None
            if desc:
                dst.set_band_description(1, desc)


def _sanitize_for_filename(name: str, default: str) -> str:
    if not name:
        return default
    name = name.strip().lower().replace(" ", "_")
    name = re.sub(r"[^a-z0-9_\-]+", "", name)
    return name or default


def export_all_bands_to_single_tifs(
    input_tif: Union[str, Path],
    out_dir: Optional[Union[str, Path]] = None,
    prefix: Optional[str] = None,
    include_band_index: bool = True,
    force_best_compression: bool = True,
    compress: Optional[str] = None,
    zstd_level: int = 9,
    blocksize: int = 256,
    *,
    verbose: bool = True,
) -> None:
    """
    Export each band of a multiband GeoTIFF to its own single-band GeoTIFF.
    """
    input_tif = Path(input_tif)

    if out_dir is None:
        out_dir = input_tif.parent / f"{input_tif.stem}_bands"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if prefix is None:
        prefix = input_tif.stem

    with rasterio.open(input_tif) as src:
        descriptions = src.descriptions
        base_profile = src.profile.copy()

        for band_index in range(1, src.count + 1):
            desc = descriptions[band_index - 1] if descriptions else ""
            default_name = f"band{band_index:02d}"
            slug = _sanitize_for_filename(desc, default=default_name)

            out_name = (
                f"{prefix}_b{band_index:02d}_{slug}.tif"
                if include_band_index
                else f"{prefix}_{slug}.tif"
            )
            out_path = out_dir / out_name

            band_data = src.read(band_index)
            band_profile = base_profile.copy()
            band_profile.update(count=1, dtype=band_data.dtype, nodata=src.nodata)

            if force_best_compression:
                band_profile = apply_best_tiff_creation_options(band_profile)

            if compress is not None:
                band_profile = apply_requested_compression_options(
                    band_profile, compress=compress, zstd_level=zstd_level, blocksize=blocksize
                )

            with rasterio.open(out_path, "w", **band_profile) as dst:
                dst.write(band_data, 1)
                if desc:
                    dst.set_band_description(1, desc)
                dst.update_tags(**src.tags())

            if verbose:
                print(f"[fgmax] wrote band {band_index} ({desc!r}) -> {out_path}")


# --------------------------------------------------------------------------------------
# Align / merge single-band rasters (best compression by default)
# --------------------------------------------------------------------------------------

def align_and_crop_single_band_rasters(
    input_tifs: List[Union[str, Path]],
    output_tif: Union[str, Path],
    nodata_value: float = -9999.0,
    resampling: Resampling = Resampling.nearest,
    force_best_compression: bool = True,
    compress: Optional[str] = None,
    zstd_level: int = 9,
    blocksize: int = 256,
    *,
    verbose: bool = True,
) -> None:
    """
    Align and merge single-band rasters using first-raster priority.
    Only fills nodata regions with valid data from lower-priority rasters.
    """
    input_tifs = [Path(p) for p in input_tifs]
    output_tif = Path(output_tif)

    sources = [rasterio.open(p) for p in input_tifs]
    try:
        target_crs = sources[0].crs
        for src in sources:
            if src.crs != target_crs:
                raise ValueError("All input rasters must have the same CRS.")

        res_x = min(src.res[0] for src in sources)
        res_y = min(src.res[1] for src in sources)

        bounds_list = [src.bounds for src in sources]
        lefts, bottoms, rights, tops = zip(*[(b.left, b.bottom, b.right, b.top) for b in bounds_list])
        union = (min(lefts), min(bottoms), max(rights), max(tops))

        from rasterio.transform import from_origin
        width = int((union[2] - union[0]) / res_x)
        height = int((union[3] - union[1]) / res_y)
        transform = from_origin(union[0], union[3], res_x, res_y)

        merged = np.full((height, width), nodata_value, dtype=np.float32)

        for src in sources:
            band = src.read(1)
            reprojected = np.full((height, width), nodata_value, dtype=np.float32)

            reproject(
                source=band,
                destination=reprojected,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=target_crs,
                dst_nodata=nodata_value,
                resampling=resampling,
            )

            mask = (merged == nodata_value) & (reprojected != nodata_value)
            merged[mask] = reprojected[mask]

        profile = sources[0].profile.copy()
        profile.update(
            height=height,
            width=width,
            transform=transform,
            count=1,
            dtype="float32",
            nodata=nodata_value,
        )

        if force_best_compression:
            profile = apply_best_tiff_creation_options(profile)

        if compress is not None:
            profile = apply_requested_compression_options(
                profile, compress=compress, zstd_level=zstd_level, blocksize=blocksize
            )
        else:
            profile = apply_requested_compression_options(
                profile,
                compress=profile.get("compress"),
                zstd_level=zstd_level,
                blocksize=blocksize,
            )

        with rasterio.open(output_tif, "w", **profile) as dst:
            dst.write(merged.astype(np.float32, copy=False), 1)

        if verbose:
            print(f"[fgmax] merged single-band raster -> {output_tif}")

    finally:
        for src in sources:
            src.close()


# --------------------------------------------------------------------------------------
# Convenience wrappers (kept close to your existing names)
# --------------------------------------------------------------------------------------

def extract_band_all(
    fgmax_nos: List[int],
    date_str: str,
    band_index: int,
    output_dir: Union[str, Path] = ".",
) -> None:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for no in fgmax_nos:
        stem = f"fgmax{no:04d}"
        infile = Path(f"{stem}_{date_str}.tif")
        outfile = output_dir / f"{stem}_{date_str}_band{band_index}.tif"
        extract_single_band(infile, outfile, band_index=band_index, force_best_compression=True)


def merge_band_subset(
    fgmax_nos: List[int],
    date_str: str,
    band_index: int,
    output_path: Union[str, Path],
    input_dir: Union[str, Path] = ".",
    nodata_value: float = -9999.0,
) -> None:
    input_dir = Path(input_dir)
    input_tifs = [input_dir / f"fgmax{no:04d}_{date_str}_band{band_index}.tif" for no in fgmax_nos]
    align_and_crop_single_band_rasters(
        input_tifs,
        Path(output_path),
        nodata_value=nodata_value,
        resampling=Resampling.nearest,
        force_best_compression=True,
    )