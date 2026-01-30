# fgmax_tools.py
"""
fgmax_tools.py

Utilities for reading GeoClaw/D-Claw fgmax outputs and writing GeoTIFFs.

Key behaviors / changes (2026-01-29):
- Consistent "best" GeoTIFF creation options everywhere we WRITE outputs:
    - compress = ZSTD (level 9)
    - predictor = 3 for float rasters (2 for integer)
    - tiled = True, blocksize = 256x256
    - bigtiff = IF_SAFER
- Keeps band descriptions and dataset tags.
- Fixes a long-standing parse bug in parse_fgmax_grids_data(): header parsing now reads RHS of '=' / ':'.
- Removes duplicate legacy readers; keeps one robust reader (read_fgmax_txt).
- Provides a small helper to build a consistent output profile and apply "best" creation options.

Assumptions:
- fgmax000x.txt column structure:
    col 1-4: x y AMR B
    then N max values
    then N argmax times
    then arrival time
- Derived band max(eta) = max(h) + B
"""

from __future__ import annotations

import json
import re
import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
from rasterio.merge import merge


# --------------------------------------------------------------------------------------
# GeoTIFF "best" creation defaults (applied to all outputs we WRITE)
# --------------------------------------------------------------------------------------

BEST_TIFF_CREATION_DEFAULTS = dict(
    compress="zstd",
    zstd_level=9,
    tiled=True,
    blockxsize=256,
    blockysize=256,
    bigtiff="if_safer",
    # predictor added dynamically based on dtype
)


def _predictor_for_dtype(dtype) -> int:
    """
    Choose GeoTIFF predictor based on dtype.
    - 3: floating point predictor (best for float32/float64 grids)
    - 2: horizontal differencing (integers)
    - 1: none
    """
    dt = np.dtype(dtype)
    if dt.kind == "f":
        return 3
    if dt.kind in ("i", "u"):
        return 2
    return 1


def apply_best_tiff_creation_options(profile: Dict) -> Dict:
    """
    Return a copy of profile with best creation options applied.
    Sets predictor based on dtype in profile (default predictor=3 for float rasters).
    """
    p = dict(profile)
    p.update(BEST_TIFF_CREATION_DEFAULTS)
    # Ensure predictor consistent with dtype
    p["predictor"] = _predictor_for_dtype(p.get("dtype", "float32"))
    return p


# --------------------------------------------------------------------------------------
# Metadata helpers
# --------------------------------------------------------------------------------------

def load_fgmax_metadata_json(json_path: str | Path) -> Dict[int, dict]:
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
        "created_by": "fgmax_tools.py",
    }


# --------------------------------------------------------------------------------------
# fgmax_grids.data parsing
# --------------------------------------------------------------------------------------

def parse_fgmax_grids_data(data_path: str | Path) -> Tuple[int, List[dict]]:
    """
    Parse fgmax_grids.data and return (num_fgmax_val, grids).

    Fix: header parsing now reads the RHS of '=' or ':'.
    """
    data_path = Path(data_path)
    with open(data_path, "r") as f:
        lines = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]

    num_fgmax_val = None
    num_fgmax_grids = None
    header_end_index = 0

    for i, line in enumerate(lines):
        if "num_fgmax_val" in line and ("=" in line or ":" in line):
            try:
                rhs = line.split("=", 1)[1] if "=" in line else line.split(":", 1)[1]
                num_fgmax_val = int(rhs.strip().split()[0])
            except Exception as e:
                raise ValueError(f"Error parsing num_fgmax_val from line: {line}") from e

        if "num_fgmax_grids" in line and ("=" in line or ":" in line):
            try:
                rhs = line.split("=", 1)[1] if "=" in line else line.split(":", 1)[1]
                num_fgmax_grids = int(rhs.strip().split()[0])
            except Exception as e:
                raise ValueError(f"Error parsing num_fgmax_grids from line: {line}") from e

        if num_fgmax_val is not None and num_fgmax_grids is not None:
            header_end_index = i + 1
            break

    if num_fgmax_val is None or num_fgmax_grids is None:
        raise ValueError("Could not find 'num_fgmax_val' and 'num_fgmax_grids' in header.")

    grids: List[dict] = []
    idx = header_end_index

    def next_value_as(type_):
        nonlocal idx
        while idx < len(lines) and (not lines[idx].strip() or lines[idx].startswith("#")):
            idx += 1
        if idx >= len(lines):
            raise ValueError("Unexpected end of fgmax_grids.data while parsing grid blocks.")
        val = lines[idx].split("#", 1)[0].strip()
        idx += 1
        return type_(val)

    for igrid in range(num_fgmax_grids):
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
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "arg max(h)", "arrival time", "max(eta)"
        ]
    if num_fgmax_val == 2:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "max(speed)", "arg max(h)", "arg max(speed)",
            "arrival time", "max(eta)"
        ]
    if num_fgmax_val == 5:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "max(speed)", "max(momentum)", "max(momentum flux)", "min(h)",
            "arg max(h)", "arg max(speed)", "arg max(momentum)", "arg max(momentum flux)", "arg min(h)",
            "arrival time", "max(eta)"
        ]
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
    txt_path: str | Path,
    num_points: int,
    num_columns: int,
    nodata_fill: float = -9999.0,
) -> np.ndarray:
    """
    Read fgmax000x.txt into an array (num_points, num_columns) float32.

    - Skips short lines.
    - On malformed token(s), falls back to per-column parsing with nodata_fill.
    - Stops after reading num_points rows.
    """
    txt_path = Path(txt_path)
    print(f"reading file: {txt_path}, columns: {num_columns}")

    data = np.empty((num_points, num_columns), dtype=np.float32)
    filled = 0

    with open(txt_path, "r") as f:
        for lineno, line in enumerate(f, 1):
            tokens = line.strip().split()
            if len(tokens) < num_columns:
                continue

            try:
                floats = [float(tok.replace(")", "").replace("(", "")) for tok in tokens[:num_columns]]
                data[filled, :] = floats
            except ValueError:
                # Fallback: parse each token individually
                row = np.full((num_columns,), nodata_fill, dtype=np.float32)
                for col in range(num_columns):
                    tok = tokens[col].replace(")", "").replace("(", "")
                    try:
                        row[col] = float(tok)
                    except ValueError:
                        # keep nodata_fill
                        pass
                data[filled, :] = row

            filled += 1
            if filled >= num_points:
                break

    if filled < num_points:
        print(f"Warning: only {filled} of {num_points} points read")
        data = data[:filled]

    return data


def sanitize_for_float32(arr: np.ndarray, fill_val: float) -> np.ndarray:
    """
    Replace extreme sentinels and clip to float32 representable range.
    """
    arr = np.where(arr < -1e20, fill_val, arr)
    return np.clip(arr, np.finfo(np.float32).min, np.finfo(np.float32).max)


# --------------------------------------------------------------------------------------
# Main writer: multi-band fgmax GeoTIFFs
# --------------------------------------------------------------------------------------

def make_all_fgmax_geotiffs(
    data_dir: str | Path,
    out_dir: str | Path = ".",
    arrival_nodata: float = -9999.0,
    output_crs: str = "EPSG:4326",
    json_metadata_path: Optional[str | Path] = None,
    rundate: Optional[str] = None,
    mask_by_wetness: bool = True,
    mask_time_bands: bool = True,
    mask_min_h: bool = False,
    blocksize: int = 256,
    zstd_level: int = 9,
) -> None:
    """
    Create multi-band fgmax GeoTIFFs from fgmax000x.txt files.

    Output GeoTIFF creation options (consistent, "best"):
      - ZSTD compression (level zstd_level)
      - predictor=3 for float32
      - tiled, blocksize=blocksize
      - BIGTIFF=IF_SAFER
    """
    data_dir = Path(data_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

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
            print(f"Warning: missing {txt_path}, skipping")
            continue

        # fgmax text columns: x y amr b [N max vals] [N argmax times] arrival
        num_columns = 4 + 2 * num_fgmax_val + 1
        raw = read_fgmax_txt(txt_path, num_points, num_columns, nodata_fill=arrival_nodata)

        if raw.shape[0] != num_points:
            raise ValueError(
                f"{txt_path} read {raw.shape[0]} rows but expected {num_points}. "
                f"(If file is incomplete, decide how you want to pad.)"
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

        # Arrival sentinel mask (keep your original convention: arrival < 0 => nodata)
        arrival_masked = np.where(arrival < 0, arrival_nodata, arrival)
        vals[-2] = arrival_masked  # arrival time band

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

        # Apply best creation options + requested tuning
        profile = apply_best_tiff_creation_options(profile)
        profile.update(
            zstd_level=int(zstd_level),
            blockxsize=int(blocksize),
            blockysize=int(blocksize),
        )

        tif_name = f"fgmax{fgno:04d}_{rundate}.tif" if rundate else f"fgmax{fgno:04d}.tif"
        tif_path = out_dir / tif_name

        with rasterio.open(tif_path, "w", **profile) as dst:
            for i, arr in enumerate(vals, start=1):
                arr2 = sanitize_for_float32(arr, arrival_nodata).astype(np.float32, copy=False)
                dst.write(arr2, i)
                dst.set_band_description(i, band_names[i - 1])

            # Tags
            if metadata_by_fgno and fgno in metadata_by_fgno:
                tags = {k: str(v) for k, v in metadata_by_fgno[fgno].items()}
            else:
                tags = create_fgmax_tag_dict(grid)

            if rundate:
                tags["rundate"] = rundate

            # record compression settings for provenance
            tags["compress"] = str(profile.get("compress"))
            tags["zstd_level"] = str(profile.get("zstd_level"))
            tags["predictor"] = str(profile.get("predictor"))
            tags["tiled"] = str(profile.get("tiled"))
            tags["blockxsize"] = str(profile.get("blockxsize"))
            tags["blockysize"] = str(profile.get("blockysize"))

            dst.update_tags(**tags)

        print(f"Saved {tif_path} with {len(vals)} bands.")


# --------------------------------------------------------------------------------------
# Single-band extraction / export helpers
# --------------------------------------------------------------------------------------

def extract_single_band(
    input_tif: str | Path,
    output_tif: str | Path,
    band_index: int,
    force_best_compression: bool = True,
) -> None:
    """
    Extract a single band (1-based index) from a multi-band GeoTIFF.
    If force_best_compression=True, output is written with the BEST creation options
    (ZSTD+predictor+tiling) regardless of the input compression.
    """
    input_tif = Path(input_tif)
    output_tif = Path(output_tif)

    with rasterio.open(input_tif) as src:
        band_data = src.read(band_index)
        profile = src.profile.copy()
        profile.update(
            count=1,
            dtype=band_data.dtype,
            nodata=src.nodata,
        )
        if force_best_compression:
            profile = apply_best_tiff_creation_options(profile)

        with rasterio.open(output_tif, "w", **profile) as dst:
            dst.write(band_data, 1)
            # copy dataset-level tags
            dst.update_tags(**src.tags())
            # keep band description if present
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
    input_tif: str | Path,
    out_dir: Optional[str | Path] = None,
    prefix: Optional[str] = None,
    include_band_index: bool = True,
    force_best_compression: bool = True,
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

            if include_band_index:
                out_name = f"{prefix}_b{band_index:02d}_{slug}.tif"
            else:
                out_name = f"{prefix}_{slug}.tif"

            out_path = out_dir / out_name
            band_data = src.read(band_index)

            band_profile = base_profile.copy()
            band_profile.update(
                count=1,
                dtype=band_data.dtype,
                nodata=src.nodata,
            )
            if force_best_compression:
                band_profile = apply_best_tiff_creation_options(band_profile)

            with rasterio.open(out_path, "w", **band_profile) as dst:
                dst.write(band_data, 1)
                if desc:
                    dst.set_band_description(1, desc)
                dst.update_tags(**src.tags())

            print(f"Wrote band {band_index} ({desc!r}) to {out_path}")


# --------------------------------------------------------------------------------------
# Align / crop / merge single-band rasters (consistent best compression)
# --------------------------------------------------------------------------------------

def align_and_crop_single_band_rasters(
    input_tifs: List[str | Path],
    output_tif: str | Path,
    nodata_value: float = -9999.0,
    resampling: Resampling = Resampling.nearest,
    force_best_compression: bool = True,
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

        with rasterio.open(output_tif, "w", **profile) as dst:
            dst.write(merged.astype(np.float32, copy=False), 1)

        # Optional stats tags on band 1
        with rasterio.open(output_tif, "r+") as dst:
            data = dst.read(1, masked=True)
            # Avoid warnings if all nodata
            if data.count() > 0:
                dst.update_tags(
                    1,
                    STATISTICS_MINIMUM=float(data.min()),
                    STATISTICS_MAXIMUM=float(data.max()),
                    STATISTICS_MEAN=float(data.mean()),
                    STATISTICS_STDDEV=float(data.std()),
                )

        print(f"Merged single-band raster written to {output_tif}")

    finally:
        for src in sources:
            src.close()


def align_and_crop_to_common_extent(
    tif_paths: List[str | Path],
    out_path: str | Path,
    resampling: Resampling = Resampling.bilinear,
    force_best_compression: bool = True,
) -> None:
    """
    Reproject/crop all inputs to a common grid (union bounds at finest resolution)
    and merge them (rasterio.merge.merge). Writes a multi-band output.
    """
    tif_paths = [Path(p) for p in tif_paths]
    out_path = Path(out_path)

    sources = [rasterio.open(p) for p in tif_paths]
    try:
        crs = sources[0].crs
        for src in sources:
            if src.crs != crs:
                raise ValueError("All input rasters must have the same CRS.")

        bounds_list = [src.bounds for src in sources]
        lefts, bottoms, rights, tops = zip(*[(b.left, b.bottom, b.right, b.top) for b in bounds_list])
        union_bounds = (min(lefts), min(bottoms), max(rights), max(tops))

        res_x = min(src.res[0] for src in sources)
        res_y = min(src.res[1] for src in sources)

        from rasterio.transform import from_origin
        transform = from_origin(union_bounds[0], union_bounds[3], res_x, res_y)
        width = int((union_bounds[2] - union_bounds[0]) / res_x)
        height = int((union_bounds[3] - union_bounds[1]) / res_y)

        aligned = []
        for src in sources:
            data = np.empty((src.count, height, width), dtype=np.float32)
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=data[i - 1],
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=crs,
                    resampling=resampling,
                )
            aligned.append(data)

        merged_data, merged_transform = merge(
            aligned,
            res=(res_x, res_y),
            bounds=union_bounds,
        )

        profile = sources[0].profile.copy()
        profile.update(
            height=merged_data.shape[1],
            width=merged_data.shape[2],
            transform=merged_transform,
            count=merged_data.shape[0],
            dtype="float32",
        )

        if force_best_compression:
            profile = apply_best_tiff_creation_options(profile)

        with rasterio.open(out_path, "w", **profile) as dst:
            dst.write(merged_data.astype(np.float32, copy=False))

        print(f"Merged raster saved to {out_path}")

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
    output_dir: str | Path = ".",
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
    output_path: str | Path,
    input_dir: str | Path = ".",
    nodata_value: float = -9999.0,
) -> None:
    input_dir = Path(input_dir)
    input_tifs = [
        input_dir / f"fgmax{no:04d}_{date_str}_band{band_index}.tif" for no in fgmax_nos
    ]
    align_and_crop_single_band_rasters(
        input_tifs,
        Path(output_path),
        nodata_value=nodata_value,
        resampling=Resampling.nearest,
        force_best_compression=True,
    )
