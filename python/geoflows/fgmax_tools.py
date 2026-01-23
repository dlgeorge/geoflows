# fgmaxtools.py

import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.crs import CRS
from shapely.geometry import box
from pathlib import Path
import re

import json

def load_fgmax_metadata_json(json_path):
    """
    Load fgmax metadata from a JSON file.
    Returns a dictionary keyed by fgno.
    """
    with open(json_path, "r") as f:
        metadata_list = json.load(f)
    return {entry["fgno"]: entry for entry in metadata_list}



def parse_fgmax_grids_data(data_path):
    """
    Parse fgmax_grids.data and return list of grid metadata dictionaries and num_fgmax_val.
    """
    with open(data_path, "r") as f:
        lines = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]

    # Extract num_fgmax_val and num_fgmax_grids from lines with '=' or ':'
    num_fgmax_val = None
    num_fgmax_grids = None
    header_end_index = 0

    for i, line in enumerate(lines):
        if "num_fgmax_val" in line and ("=" in line or ":" in line):
            try:
                value = line.split("=")[0] if "=" in line else line.split(":")[0]
                num_fgmax_val = int(value.strip().split()[0])
            except Exception:
                raise ValueError(f"Error parsing num_fgmax_val from line: {line}")
        elif "num_fgmax_grids" in line and ("=" in line or ":" in line):
            try:
                value = line.split("=")[0] if "=" in line else line.split(":")[0]
                num_fgmax_grids = int(value.strip().split()[0])
            except Exception:
                raise ValueError(f"Error parsing num_fgmax_grids from line: {line}")
        if num_fgmax_val is not None and num_fgmax_grids is not None:
            header_end_index = i + 1
            break

    if num_fgmax_val is None or num_fgmax_grids is None:
        raise ValueError("Could not find 'num_fgmax_val' and 'num_fgmax_grids' in header.")

    grids = []
    i = header_end_index

    def next_value_as(type_):
        nonlocal i
        while i < len(lines) and (not lines[i].strip() or lines[i].startswith("#")):
            i += 1
        val = lines[i].split('#')[0].strip()
        i += 1
        return type_(val)

    for igrid in range(num_fgmax_grids):
        print(f"parsing grid {igrid}")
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

        grid = {
            "fgno": fgno,
            "tstart_max": tstart_max,
            "tend_max": tend_max,
            "dt_check": dt_check,
            "min_level_check": min_level_check,
            "arrival_tol": arrival_tol,
            "interp_method": interp_method,
            "point_style": point_style,
            "nx": nx,
            "ny": ny,
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2
        }

        grids.append(grid)
    return num_fgmax_val, grids



def read_fgmax_txt_legacy(txt_path, num_points, num_columns):
    """
    Read fgmax000x.txt and return data as NumPy array.
    """

    def precheck_fgmax_txt(txt_path, num_columns):
        import re
        float_pattern = re.compile(r'^[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$')
        with open(txt_path) as f:
            for lineno, line in enumerate(f, 1):
                fields = line.strip().split()
                if len(fields) < num_columns:
                    print(f"Line {lineno} too short: {fields}")
                    continue
                for col, val in enumerate(fields[:num_columns]):
                    if not float_pattern.match(val):
                        print(f"Malformed float at line {lineno}, col {col+1}: '{val}'")
                        break

    print(f"reading file: {txt_path}, columns: {num_columns}")
    precheck_fgmax_txt(txt_path, num_columns)

    sanitized_lines = []
    with open(txt_path, "r") as f:
        for lineno, line in enumerate(f, 1):
            tokens = line.strip().split()
            if len(tokens) < num_columns:
                continue
            try:
                floats = [float(token.replace(')', '').replace('(', '')) for token in tokens[:num_columns]]
                sanitized_lines.append(floats)
            except ValueError:
                print(f"Warning: skipping malformed line {lineno} in {txt_path.name}: {tokens[:num_columns]}")
                continue
            if len(sanitized_lines) >= num_points:
                break
    return np.array(sanitized_lines)



def create_fgmax_tag_dict(fgmeta):
    return {
        "fgno": str(fgmeta["fgno"]),
        "nx": str(fgmeta["nx"]),
        "ny": str(fgmeta["ny"]),
        "dx": str((fgmeta["x2"] - fgmeta["x1"]) / fgmeta["nx"]),
        "dy": str((fgmeta["y2"] - fgmeta["y1"]) / fgmeta["ny"]),
        "created_by": "make_fgmax_tif.py",
    }



def get_band_names(num_fgmax_val):
    if num_fgmax_val == 1:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "arg max(h)", "arrival time", "max(eta)"
        ]
    elif num_fgmax_val == 2:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "max(speed)", "arg max(h)", "arg max(speed)",
            "arrival time", "max(eta)"
        ]
    elif num_fgmax_val == 5:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "max(speed)", "max(momentum)", "max(momentum flux)", "min(h)",
            "arg max(h)", "arg max(speed)", "arg max(momentum)", "arg max(momentum flux)", "arg min(h)",
            "arrival time", "max(eta)"
        ]
    else:
        raise ValueError(f"Unsupported num_fgmax_val: {num_fgmax_val}")

def apply_fgmax_wetness_strategy(vals, band_names, arrival_nodata=-9999.0,
                                mask_time_bands=True, mask_min_h=False):
    """
    Apply wetness-based nodata masking:
      - wet := max(h) > 0
      - NEVER mask: x, y, AMR Level, b
      - Mask-by-wetness: max(h), max(eta), and optionally min(h), plus optionally time bands
      - For speed/momentum/flux: mask only where never wet (0 stays valid where wet)

    Parameters
    ----------
    vals : list[np.ndarray]
        Band arrays in the same order as band_names. Each shape (ny, nx).
    band_names : list[str]
    arrival_nodata : float
        Output nodata value to burn in.
    mask_time_bands : bool
        If True, mask arg max(...) and arrival time where never wet.
    mask_min_h : bool
        If True, mask min(h) where never wet. If False, leave min(h) unchanged.
    """
    # Find required indices
    try:
        ih = band_names.index("max(h)")
    except ValueError:
        raise ValueError("Band 'max(h)' not found; cannot define wetness mask.")

    wet = vals[ih] > 0

    # Bands that should NEVER be masked, per your request
    never_mask = {"x", "y", "AMR Level", "b"}

    # Bands to mask where never wet (do NOT test for 0; keep 0 as valid where wet)
    wet_masked = {"max(h)", "max(eta)"}

    # These are legitimate 0 if wet, but meaningless if never wet
    for nm in ["max(speed)", "max(momentum)", "max(momentum flux)"]:
        if nm in band_names:
            wet_masked.add(nm)

    if mask_min_h and "min(h)" in band_names:
        wet_masked.add("min(h)")

    # Optionally mask time-like bands (0 is meaningful, but times over dry land aren’t)
    time_like = set()
    if mask_time_bands:
        time_like |= {n for n in band_names if n.startswith("arg ")}
        if "arrival time" in band_names:
            time_like.add("arrival time")

    # Apply masks
    for i, name in enumerate(band_names):
        if name in never_mask:
            continue
        if (name in wet_masked) or (name in time_like):
            arr = vals[i]
            vals[i] = np.where(wet, arr, arrival_nodata)

    return vals

def make_all_fgmax_geotiffs(
    data_dir,
    out_dir=".",
    arrival_nodata=-9999,
    output_crs="EPSG:4326",
    compress="deflate",
    json_metadata_path=None,
    rundate=None,
    mask_by_wetness=True,
):
    """
    Create multi-band fgmax GeoTIFFs from fgmax000x.txt files.

    Wetness-based masking strategy (if mask_by_wetness=True):
      - Define wet := max(h) > 0
      - NEVER mask: x, y, AMR Level, b
      - Mask-by-wetness: max(h), max(speed), max(momentum), max(momentum flux), min(h), max(eta)
      - Time-like bands (arg max/min..., arrival time) masked by wetness as well
      - 0 values are preserved where wet (e.g., stagnant-but-wet speed=0 is valid)
    """
    import datetime
    data_dir = Path(data_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    metadata_by_fgno = None
    if json_metadata_path:
        metadata_by_fgno = load_fgmax_metadata_json(json_metadata_path)

    if rundate is None:
        fgmax_file = data_dir / "fgmax_grids.data"
        rundate = datetime.datetime.fromtimestamp(fgmax_file.stat().st_mtime).strftime("%Y-%m-%d")

    num_fgmax_val, grids = parse_fgmax_grids_data(data_dir / "fgmax_grids.data")
    band_names = get_band_names(num_fgmax_val)

    # Precompute index helpers for band masking
    never_mask = {"x", "y", "AMR Level", "b"}
    wet_masked = {
        "max(h)", "max(speed)", "max(momentum)", "max(momentum flux)", "min(h)", "max(eta)"
    }
    time_like = {n for n in band_names if n.startswith("arg ")} | {"arrival time"}

    for grid in grids:
        fgno = grid["fgno"]
        nx, ny = grid["nx"], grid["ny"]
        num_points = nx * ny

        txt_path = data_dir / f"fgmax{fgno:04d}.txt"
        if not txt_path.exists():
            print(f"Warning: missing {txt_path}, skipping")
            continue

        # fgmax text columns: x y amr b [N max vals] [N argmax times] arrival
        num_columns = 4 + 2 * num_fgmax_val + 1
        raw = read_fgmax_txt(txt_path, num_points, num_columns)

        x = raw[:, 0].reshape(ny, nx)
        y = raw[:, 1].reshape(ny, nx)
        amr = raw[:, 2].reshape(ny, nx)
        B = raw[:, 3].reshape(ny, nx)
        arrival = raw[:, -1].reshape(ny, nx)

        # Build vals list in same order as get_band_names()
        vals = [x, y, amr, B]
        for i in range(num_fgmax_val):
            vals.append(raw[:, 4 + i].reshape(ny, nx))  # max values
        for i in range(num_fgmax_val):
            vals.append(raw[:, 4 + num_fgmax_val + i].reshape(ny, nx))  # arg max times
        vals.append(arrival)  # arrival time

        # Derived max(eta) = max(h) + B (max(h) is always first max value, at vals[4])
        eta = vals[4] + B
        vals.append(eta)

        # Sanitize arrival sentinel: keep your original logic
        # (If you want a different sentinel test later, we can adjust.)
        arrival_masked = np.where(arrival < 0, arrival_nodata, arrival)
        # arrival time is second-to-last band (before max(eta))
        vals[-2] = arrival_masked

        # Flip to match raster orientation
        vals = [np.flipud(arr) for arr in vals]

        # Apply wetness-based masking
        if mask_by_wetness:
            try:
                ih = band_names.index("max(h)")
            except ValueError:
                raise ValueError("Band 'max(h)' not found; cannot define wetness mask.")

            wet = vals[ih] > 0  # define wetness from max(h)

            for i, name in enumerate(band_names):
                if name in never_mask:
                    continue

                if (name in wet_masked) or (name in time_like):
                    vals[i] = np.where(wet, vals[i], arrival_nodata)

        transform = from_bounds(grid["x1"], grid["y1"], grid["x2"], grid["y2"], nx, ny)

        profile = {
            "driver": "GTiff",
            "height": ny,
            "width": nx,
            "count": len(vals),
            "dtype": "float32",
            "crs": CRS.from_string(output_crs),
            "transform": transform,
            "nodata": arrival_nodata,
            "compress": compress,
        }

        # Your override: zstd
        profile.update({
            "compress": "zstd",
            "zstd_level": 9
        })

        tif_name = f"fgmax{fgno:04d}_{rundate}.tif" if rundate else f"fgmax{fgno:04d}.tif"
        tif_path = out_dir / tif_name

        with rasterio.open(tif_path, "w", **profile) as dst:
            for i, arr in enumerate(vals):
                arr = sanitize_for_float32(arr, arrival_nodata)
                dst.write(arr.astype("float32"), i + 1)
                dst.set_band_description(i + 1, band_names[i])

            if metadata_by_fgno and fgno in metadata_by_fgno:
                tags = {k: str(v) for k, v in metadata_by_fgno[fgno].items()}
            else:
                tags = create_fgmax_tag_dict(grid)

            if rundate:
                tags["rundate"] = rundate
            dst.update_tags(**tags)

        print(f"Saved {tif_path} with {len(vals)} bands.")


def make_all_fgmax_geotiffs_deprecated(
    data_dir,
    out_dir=".",
    arrival_nodata=-9999,
    output_crs="EPSG:4326",
    compress="deflate",
    json_metadata_path=None,
    rundate=None):  # rundate can be inferred from file mtime if not provided
    import datetime
    data_dir = Path(data_dir)
    out_dir = Path(out_dir)

    metadata_by_fgno = None
    if json_metadata_path:
        metadata_by_fgno = load_fgmax_metadata_json(json_metadata_path)


    if rundate is None:
        fgmax_file = data_dir / "fgmax_grids.data"
        rundate = datetime.datetime.fromtimestamp(fgmax_file.stat().st_mtime).strftime("%Y-%m-%d")
    num_fgmax_val, grids = parse_fgmax_grids_data(data_dir / "fgmax_grids.data")
    band_names = get_band_names(num_fgmax_val)

    for grid in grids:
        fgno = grid["fgno"]
        nx, ny = grid["nx"], grid["ny"]
        num_points = nx * ny

        txt_path = data_dir / f"fgmax{fgno:04d}.txt"
        if not txt_path.exists():
            print(f"Warning: missing {txt_path}, skipping")
            continue

        num_columns = 4 + 2 * num_fgmax_val + 1
        raw = read_fgmax_txt(txt_path, num_points, num_columns)

        x = raw[:, 0].reshape(ny, nx)
        y = raw[:, 1].reshape(ny, nx)
        amr = raw[:, 2].reshape(ny, nx)
        B = raw[:, 3].reshape(ny, nx)
        arrival = raw[:, -1].reshape(ny, nx)

        vals = [x, y, amr, B]
        for i in range(num_fgmax_val):
            vals.append(raw[:, 4 + i].reshape(ny, nx))
        for i in range(num_fgmax_val):
            vals.append(raw[:, 4 + num_fgmax_val + i].reshape(ny, nx))
        vals.append(arrival)

        # max_eta = depth + B (assumes depth is 5th column, i.e., index 4)
        eta = vals[4] + B
        #eta = np.where(arrival < 0, arrival_nodata, eta)
        vals.append(eta)

        # Apply arrival mask to arrival band
        arrival_masked = np.where(arrival < 0, arrival_nodata, arrival)
        vals[-2] = arrival_masked

        vals = [np.flipud(arr) for arr in vals]
        vals = apply_fgmax_wetness_strategy(
        vals,
        band_names,
        arrival_nodata=arrival_nodata,
        mask_time_bands=True,   # recommended
        mask_min_h=False        # per your note: min(h) is ambiguous; default False
        )


        transform = from_bounds(grid["x1"], grid["y1"], grid["x2"], grid["y2"], nx, ny)

        profile = {
            "driver": "GTiff",
            "height": ny,
            "width": nx,
            "count": len(vals),
            "dtype": "float32",
            "crs": CRS.from_string(output_crs),
            "transform": transform,
            "nodata": arrival_nodata,
            "compress": compress
        }

        profile.update({

            "compress": "zstd",
            "zstd_level": 9
        })



        tif_name = f"fgmax{fgno:04d}_{rundate}.tif" if rundate else f"fgmax{fgno:04d}.tif"
        tif_path = out_dir / tif_name
        with rasterio.open(tif_path, "w", **profile) as dst:
            for i, arr in enumerate(vals):
                arr = sanitize_for_float32(arr, arrival_nodata)
                dst.write(arr.astype("float32"), i + 1)
                dst.set_band_description(i + 1, band_names[i])
            if metadata_by_fgno and fgno in metadata_by_fgno:
                tags = {k: str(v) for k, v in metadata_by_fgno[fgno].items()}
            else:
                tags = create_fgmax_tag_dict(grid)

            if rundate:
                tags["rundate"] = rundate
            dst.update_tags(**tags)

        print(f"Saved {tif_path} with {len(vals)} bands.")


import rasterio
from pathlib import Path

def extract_single_band(input_tif, output_tif, band_index):
    """
    Extract a single band (1-based index) from a multi-band GeoTIFF.
    """
    with rasterio.open(input_tif) as src:
        band_data = src.read(band_index)
        profile = src.profile.copy()
        profile.update({
            "count": 1,
            "dtype": band_data.dtype,
            "nodata": src.nodata
        })

        with rasterio.open(output_tif, "w", **profile) as dst:
            dst.write(band_data, 1)
            # Copy tags if you like
            dst.update_tags(**src.tags())

from pathlib import Path
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.merge import merge
import numpy as np

def get_bounds_and_res(src):
    return src.bounds, src.res, src.crs

def intersect_bounds(bounds_list):
    lefts, bottoms, rights, tops = zip(*[(b.left, b.bottom, b.right, b.top) for b in bounds_list])
    return (
        max(lefts),     # left
        max(bottoms),   # bottom
        min(rights),    # right
        min(tops)       # top
    )

def align_and_crop_rasters_legacy(input_tifs, output_tif, band=1, arrival_nodata=-9999, output_crs="EPSG:4326"):
    from rasterio.merge import merge
    from rasterio.warp import calculate_default_transform, reproject
    from rasterio.io import MemoryFile

    # Read metadata from first raster
    with rasterio.open(input_tifs[0]) as src0:
        meta = src0.meta.copy()
        dst_crs = output_crs or src0.crs

    meta.update({
        "driver": "GTiff",
        "count": 1,
        "crs": dst_crs,
        "dtype": "float32",
        "nodata": arrival_nodata
    })

    # Create aligned array with nodata default
    mosaic = None
    for tif_path in input_tifs:
        with rasterio.open(tif_path) as src:
            data = src.read(band, resampling=Resampling.nearest)
            dst_data = np.full(data.shape, arrival_nodata, dtype=np.float32)
            reproject(
                source=data,
                destination=dst_data,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=src.transform,
                dst_crs=src.crs,
                resampling=Resampling.nearest
            )

            if mosaic is None:
                mosaic = dst_data.copy()
            else:
                overwrite_mask = (mosaic == arrival_nodata) & (dst_data != arrival_nodata)
                mosaic[overwrite_mask] = dst_data[overwrite_mask]

    meta.update({"height": mosaic.shape[0], "width": mosaic.shape[1]})

    with rasterio.open(output_tif, "w", **meta) as dst:
        dst.write(mosaic, 1)

def align_and_crop_to_common_extent(tif_paths, out_path, resampling=Resampling.bilinear):
    sources = [rasterio.open(p) for p in tif_paths]

    # Ensure same CRS
    crs = sources[0].crs
    for src in sources:
        if src.crs != crs:
            raise ValueError("All input rasters must have the same CRS.")

    # Compute intersection extent and common resolution
    bounds_list = [src.bounds for src in sources]
    intersect = intersect_bounds(bounds_list)

    # Use the smallest resolution among inputs
    res_x = min(src.res[0] for src in sources)
    res_y = min(src.res[1] for src in sources)

    # Define new transform
    from rasterio.transform import from_origin
    transform = from_origin(intersect[0], intersect[3], res_x, res_y)
    width = int((intersect[2] - intersect[0]) / res_x)
    height = int((intersect[3] - intersect[1]) / res_y)

    # Reproject and crop each input to match
    aligned = []
    for src in sources:
        data = np.empty((src.count, height, width), dtype=np.float32)
        for i in range(1, src.count + 1):
            reproject(
                source=rasterio.band(src, i),
                destination=data[i-1],
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=crs,
                resampling=resampling
            )
        aligned.append((data, transform))

    # Merge
    merged_data, merged_transform = merge(
        [d for d, _ in aligned],
        res=(res_x, res_y),
        bounds=union
    )

    # Write output
    profile = sources[0].profile.copy()
    profile.update({
        "height": merged_data.shape[1],
        "width": merged_data.shape[2],
        "transform": merged_transform,
        "count": merged_data.shape[0],
        "compress": "deflate",
        "dtype": "float32"
    })

    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(merged_data)

    for src in sources:
        src.close()

    print(f"Merged raster saved to {out_path}")

def extract_band_all(fgmax_nos, date_str, band_index, output_dir=Path(".")):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for no in fgmax_nos:
        stem = f"fgmax{no:04d}"
        infile = Path(f"{stem}_{date_str}.tif")
        outfile = output_dir / f"{stem}_{date_str}_band{band_index}.tif"
        extract_single_band(infile, outfile, band_index=band_index)


def merge_band_subset(fgmax_nos, date_str, band_index, output_path, input_dir=Path("."),nodata_value=-9999.0):
    input_dir = Path(input_dir)
    input_tifs = [
        input_dir / f"fgmax{no:04d}_{date_str}_band{band_index}.tif" for no in fgmax_nos
    ]
    align_and_crop_single_band_rasters(input_tifs, Path(output_path))



from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin

def align_and_crop_single_band_rasters(input_tifs, output_tif, nodata_value=-9999, resampling=Resampling.nearest):
    """
    Align and merge single-band rasters using first-raster priority.
    Only fills nodata regions with valid data from lower-priority rasters.

    Parameters:
        input_tifs (list of Path): Ordered list of input single-band GeoTIFFs
        output_tif (Path): Output file path
        nodata_value (float): Value used to represent nodata in output
        resampling (Resampling): Rasterio resampling strategy
    """
    # Open all sources
    sources = [rasterio.open(p) for p in input_tifs]

    # Validate consistent CRS or convert to first source's CRS
    target_crs = sources[0].crs
    for src in sources:
        if src.crs != target_crs:
            raise ValueError("All input rasters must have the same CRS.")

    # Compute common resolution (finest)
    res_x = min(src.res[0] for src in sources)
    res_y = min(src.res[1] for src in sources)

    # Compute intersection bounds
    bounds_list = [src.bounds for src in sources]
    lefts, bottoms, rights, tops = zip(*[(b.left, b.bottom, b.right, b.top) for b in bounds_list])
    intersect = (max(lefts), max(bottoms), min(rights), min(tops))

    # Compute union bounds
    bounds_list = [src.bounds for src in sources]
    lefts, bottoms, rights, tops = zip(*[(b.left, b.bottom, b.right, b.top) for b in bounds_list])
    union = (min(lefts), min(bottoms), max(rights), max(tops))


    # Define target grid
    width = int((union[2] - union[0]) / res_x)
    height = int((union[3] - union[1]) / res_y)
    transform = from_origin(union[0], union[3], res_x, res_y)

    # Initialize merged array with nodata
    merged = np.full((height, width), nodata_value, dtype=np.float32)

    # Raster priority: first has highest priority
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
            resampling=resampling
        )

        # Update merged: only where current merged is nodata and new data is valid
        mask = (merged == nodata_value) & (reprojected != nodata_value)
        merged[mask] = reprojected[mask]

    # Write output
    profile = sources[0].profile.copy()
    profile.update({
        "height": height,
        "width": width,
        "transform": transform,
        "count": 1,
        "dtype": "float32",
        "nodata": nodata_value,
        "compress": "deflate"
    })

    with rasterio.open(output_tif, "w", **profile) as dst:
        dst.write(merged, 1)

    for src in sources:
        src.close()

    with rasterio.open(output_tif, "r+") as dst:
        data = dst.read(1, masked=True)
        dst.update_tags(1,
            STATISTICS_MINIMUM=float(data.min()),
            STATISTICS_MAXIMUM=float(data.max()),
            STATISTICS_MEAN=float(data.mean()),
            STATISTICS_STDDEV=float(data.std())
    )


    print(f"Merged single-band raster written to {output_tif}")


def sanitize_for_float32(arr, fill_val):
    arr = np.where(arr < -1e20, fill_val, arr)
    return np.clip(arr, np.finfo(np.float32).min, np.finfo(np.float32).max)


def read_fgmax_txt_legacy(txt_path, num_points, num_columns):
    print(f"reading file: {txt_path}, columns: {num_columns}")

    data = np.empty((num_points, num_columns), dtype=np.float32)
    filled = 0

    with open(txt_path, "r") as f:
        for lineno, line in enumerate(f, 1):
            tokens = line.strip().split()
            if len(tokens) < num_columns:
                continue
            try:
                floats = [float(token.replace(')', '').replace('(', '')) for token in tokens[:num_columns]]
                data[filled, :] = floats
                filled += 1
                if filled >= num_points:
                    break
            except ValueError:
                print(f"Warning: skipping malformed line {lineno} in {txt_path.name}")
                continue

    if filled < num_points:
        print(f"Warning: only {filled} of {num_points} points read")
        data = data[:filled]

    return data

def read_fgmax_txt_legacy2(txt_path, num_points, num_columns, nodata_fill=-9999.0):
    print(f"reading file: {txt_path}, columns: {num_columns}")

    data = np.full((num_points, num_columns), nodata_fill, dtype=np.float32)
    filled = 0

    with open(txt_path, "r") as f:
        for lineno, line in enumerate(f, 1):
            tokens = line.strip().split()
            if len(tokens) < num_columns:
                print(f"Warning: line {lineno} too short in {txt_path.name}")
                filled += 1
                continue
            try:
                floats = [float(token.replace(')', '').replace('(', '')) for token in tokens[:num_columns]]
                data[filled, :] = floats
            except ValueError:
                print(f"Warning: inserting nodata at malformed line {lineno} in {txt_path.name}")
                # data[filled, :] already filled with nodata by default
            filled += 1
            if filled >= num_points:
                break

    if filled < num_points:
        print(f"Warning: only {filled} of {num_points} points processed (with padding)")

    return data

def read_fgmax_txt_legacy3(txt_path, num_points, num_columns, nodata_fill=-9999.0):
    print(f"reading file: {txt_path}, columns: {num_columns}")

    data = np.full((num_points, num_columns), nodata_fill, dtype=np.float32)
    filled = 0

    with open(txt_path, "r") as f:
        for lineno, line in enumerate(f, 1):
            tokens = line.strip().split()
            if len(tokens) < num_columns:
                print(f"Warning: line {lineno} too short in {txt_path.name}")
                filled += 1
                continue

            for col in range(num_columns):
                token = tokens[col].replace(')', '').replace('(', '')
                try:
                    data[filled, col] = float(token)
                except ValueError:
                    print(f"Warning: inserting nodata at line {lineno}, column {col+1}")
                    data[filled, col] = nodata_fill

            filled += 1
            if filled >= num_points:
                break

    if filled < num_points:
        print(f"Warning: only {filled} of {num_points} points processed")

    return data

def read_fgmax_txt_legacy4(txt_path, num_points, num_columns, nodata_fill=-9999.0):
    print(f"reading file: {txt_path}, columns: {num_columns}")

    data = np.empty((num_points, num_columns), dtype=np.float32)
    filled = 0

    with open(txt_path, "r") as f:
        for lineno, line in enumerate(f, 1):
            tokens = line.strip().split()
            if len(tokens) < num_columns:
                continue

            # Try fast parse first
            try:
                floats = [float(token.replace(')', '').replace('(', '')) for token in tokens[:num_columns]]
                data[filled, :] = floats
            except ValueError:
                # Fallback to per-column parsing
                for col in range(num_columns):
                    token = tokens[col].replace(')', '').replace('(', '')
                    try:
                        data[filled, col] = float(token)
                    except ValueError:
                        print(f"Warning: inserting nodata at line {lineno}, column {col+1}")
                        data[filled, col] = nodata_fill

            filled += 1
            if filled >= num_points:
                break

    if filled < num_points:
        print(f"Warning: only {filled} of {num_points} points read")
        data = data[:filled]

    return data

def read_fgmax_txt(txt_path, num_points, num_columns, nodata_fill=-9999.0):
    print(f"reading file: {txt_path}, columns: {num_columns}")

    data = np.empty((num_points, num_columns), dtype=np.float32)
    filled = 0

    with open(txt_path, "r") as f:
        for lineno, line in enumerate(f, 1):
            tokens = line.strip().split()
            if len(tokens) < num_columns:
                continue

            # Try fast parse first
            try:
                floats = [float(token.replace(')', '').replace('(', '')) for token in tokens[:num_columns]]
                data[filled, :] = floats
            except ValueError:
                # Fallback to per-column parsing
                for col in range(num_columns):
                    token = tokens[col].replace(')', '').replace('(', '')
                    try:
                        data[filled, col] = float(token)
                    except ValueError:
                        print(f"Warning: inserting nodata at line {lineno}, column {col+1}")
                        data[filled, col] = nodata_fill

            filled += 1
            if filled >= num_points:
                break

    if filled < num_points:
        print(f"Warning: only {filled} of {num_points} points read")
        data = data[:filled]

    return data


def _sanitize_for_filename(name: str, default: str) -> str:
    """
    Turn an arbitrary band description into a filesystem-safe slug.
    """
    if not name:
        return default
    # lower, strip, replace spaces with underscores
    name = name.strip().lower().replace(" ", "_")
    # remove characters that are not alphanumeric, underscore, or dash
    name = re.sub(r"[^a-z0-9_\-]+", "", name)
    return name or default


from pathlib import Path
import rasterio

def export_all_bands_to_single_tifs(
    input_tif,
    out_dir=None,
    prefix=None,
    include_band_index=True,
):
    """
    Export each band of a multiband GeoTIFF to its own single-band GeoTIFF.

    Parameters
    ----------
    input_tif : str or Path
        Path to the multiband GeoTIFF (e.g., an fgmax TIFF).
    out_dir : str or Path or None
        Directory to write outputs in. Defaults to a folder named
        '<input_stem>_bands' next to input.
    prefix : str or None
        Prefix for output filenames. Defaults to input stem (e.g., 'fgmax0000_2025-09-12').
    include_band_index : bool
        If True, output names include band index (e.g. '..._b05_maxh.tif').
    """
    input_tif = Path(input_tif)

    if out_dir is None:
        out_dir = input_tif.parent / f"{input_tif.stem}_bands"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if prefix is None:
        prefix = input_tif.stem

    with rasterio.open(input_tif) as src:
        descriptions = src.descriptions  # tuple of band descriptions (may be None)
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

            # Build output profile for single-band GeoTIFF
            band_profile = base_profile.copy()
            band_profile.update(
                count=1,
                dtype=band_data.dtype,
                nodata=src.nodata,
            )

            with rasterio.open(out_path, "w", **band_profile) as dst:
                dst.write(band_data, 1)

                # carry band description over
                if desc:
                    dst.set_band_description(1, desc)

                # copy global tags (dataset-level)
                dst.update_tags(**src.tags())

                # optionally copy band-level tags if you ever add them later
                # dst.update_tags(1, **src.tags(band_index))

            print(f"Wrote band {band_index} ({desc!r}) to {out_path}")






