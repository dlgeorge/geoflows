# fgmaxtools.py

import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.crs import CRS
from shapely.geometry import box
from pathlib import Path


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



def read_fgmax_txt(txt_path, num_points, num_columns):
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



def make_all_fgmax_geotiffs(
    data_dir,
    out_dir=".",
    arrival_nodata=-1e99,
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
        eta = np.where(arrival < 0, arrival_nodata, eta)
        vals.append(eta)

        # Apply arrival mask to arrival band
        arrival_masked = np.where(arrival < 0, arrival_nodata, arrival)
        vals[-2] = arrival_masked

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

        tif_name = f"fgmax{fgno:04d}_{rundate}.tif" if rundate else f"fgmax{fgno:04d}.tif"
        tif_path = out_dir / tif_name
        with rasterio.open(tif_path, "w", **profile) as dst:
            for i, arr in enumerate(vals):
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
