#gistools.py
import json
import csv
import geopandas as gpd
from shapely.geometry import Point, mapping, box, Polygon
import pandas as pd
from pathlib import Path

def make_rectangle_gdf_from_json(
    input_json_path,
    output_gpkg_path,
    layer_name,
    crs="EPSG:4326"
):
    """
    Create a polygon layer of rectangles from a JSON file.

    Parameters:
        input_json_path (str): Path to input JSON file containing rectangle definitions.
        output_gpkg_path (str): Path to output GeoPackage (.gpkg) file.
        layer_name (str): Name of the layer to create in the GeoPackage.
        crs (str): Coordinate Reference System (e.g., 'EPSG:4326'). Default is WGS84.
    """
    # Load JSON
    with open(input_json_path, "r") as f:
        rect_data = json.load(f)

    geoms = []
    attrs = []

    for rect in rect_data:
        xmin = rect["xmin"]
        ymin = rect["ymin"]
        xmax = rect["xmax"]
        ymax = rect["ymax"]

        # Create geometry
        geom = box(xmin, ymin, xmax, ymax)
        geoms.append(geom)

        # Keep all attributes, including bounding box values
        attrs.append(rect)

    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(attrs, geometry=geoms, crs=crs)

    # Write to GeoPackage
    gdf.to_file(output_gpkg_path, layer=layer_name, driver="GPKG")
    print(f"Saved {len(gdf)} rectangles to '{output_gpkg_path}', layer '{layer_name}'.")

import json
import geopandas as gpd
from shapely.geometry import Point

#----------------------------------------------------------------------------------
def make_points_from_json(
    input_json_path,
    output_gpkg_path,
    layer_name,
    crs="EPSG:4326"
):
    """
    Create a point layer from a JSON file containing coordinates and attributes.

    Parameters:
        input_json_path (str): Path to input JSON file containing point definitions.
        output_gpkg_path (str): Path to output GeoPackage (.gpkg) file.
        layer_name (str): Name of the layer to create in the GeoPackage.
        crs (str): Coordinate Reference System (e.g., 'EPSG:4326'). Default is WGS84.
    """
    # Load JSON
    with open(input_json_path, "r") as f:
        point_data = json.load(f)

    geoms = []
    attrs = []

    for point in point_data:
        x = point["x"]
        y = point["y"]

        # Create geometry
        geom = Point(x, y)
        geoms.append(geom)

        # Keep all attributes, including x, y if desired
        attrs.append(point)

    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(attrs, geometry=geoms, crs=crs)

    # Write to GeoPackage
    gdf.to_file(output_gpkg_path, layer=layer_name, driver="GPKG")
    print(f"Saved {len(gdf)} points to '{output_gpkg_path}', layer '{layer_name}'.")



def create_points_from_csv(
    input_csv_path,
    output_gpkg_path,
    layer_name,
    crs="EPSG:4326"
):
    """
    Create a point layer from a CSV file.

    Assumes:
        - The first row is a header and should be skipped.
        - Columns are: [ignored], no, x, y, ...

    Parameters:
        input_csv_path (str): Path to the CSV file.
        output_gpkg_path (str): Path to output GeoPackage file.
        layer_name (str): Name of the layer in the GPKG.
        crs (str): Coordinate Reference System (default EPSG:4326).
    """
    geoms = []
    attrs = []

    with open(input_csv_path, newline='') as csvfile:
        reader = csv.reader(csvfile)
        next(reader)  # skip header row

        for row in reader:
            try:
                no = row[0]
                x = float(row[1])
                y = float(row[2])
                descrip = row[3]
                geom = Point(x, y)

                geoms.append(geom)
                attrs.append({"no": no, "descrip":descrip})
            except (IndexError, ValueError):
                print(f"Skipping invalid row: {row}")
                continue

    gdf = gpd.GeoDataFrame(attrs, geometry=geoms, crs=crs)
    gdf.to_file(output_gpkg_path, layer=layer_name, driver="GPKG")

    print(f"Saved {len(gdf)} points from CSV to '{output_gpkg_path}', layer '{layer_name}'.")


def convert_csv_to_geojson_points(input_csv_path, output_geojson_path, x_field="x", y_field="y"):
    """
    Converts a CSV file of points into a GeoJSON FeatureCollection.

    Parameters:
        input_csv_path (str): Path to CSV file with headers.
        output_geojson_path (str): Path to output GeoJSON file.
        x_field (str): Name of the column containing X coordinates (default 'x').
        y_field (str): Name of the column containing Y coordinates (default 'y').

    Assumes:
        - CSV file has a header row
        - At minimum, it includes x_field and y_field columns
    """
    features = []

    with open(input_csv_path, newline='') as csvfile:
        reader = csv.DictReader(csvfile)

        for row in reader:
            try:
                x = float(row[x_field])
                y = float(row[y_field])
                point = Point(x, y)

                # Exclude geometry fields from properties
                properties = {k: v for k, v in row.items() if k not in [x_field, y_field]}

                feature = {
                    "type": "Feature",
                    "geometry": mapping(point),
                    "properties": properties
                }

                features.append(feature)
            except (ValueError, KeyError) as e:
                print(f"Skipping row due to error: {e} | Row: {row}")
                continue

    geojson = {
        "type": "FeatureCollection",
        "features": features
    }

    with open(output_geojson_path, "w") as f:
        json.dump(geojson, f, indent=2)

    print(f"Saved {len(features)} features to GeoJSON: {output_geojson_path}")

import geopandas as gpd

def geojson_to_geopackage(
    input_geojson_path,
    output_gpkg_path,
    layer_name
):
    """
    Reads a GeoJSON file and writes it as a layer in a GeoPackage.
    """
    gdf = gpd.read_file(input_geojson_path)
    gdf.to_file(output_gpkg_path, layer=layer_name, driver="GPKG")
    print(f"Saved {len(gdf)} features to '{output_gpkg_path}', layer '{layer_name}'")


import json
import geopandas as gpd
from shapely.geometry import Point, shape

def create_points_layer_from_json(input_json_path, output_gpkg_path, layer_name, crs="EPSG:4326"):
    """
    Creates a GeoPackage point layer from a JSON file.

    Supports:
    - Flat list of dicts with 'x' and 'y' keys
    - GeoJSON FeatureCollection

    Parameters:
        input_json_path (str): Path to input JSON or GeoJSON file
        output_gpkg_path (str): Output GeoPackage file
        layer_name (str): Name of the layer inside the GPKG
        crs (str): CRS to assign if not present (default EPSG:4326)
    """
    with open(input_json_path) as f:
        data = json.load(f)

    if isinstance(data, dict) and data.get("type") == "FeatureCollection":
        # GeoJSON input
        gdf = gpd.GeoDataFrame.from_features(data["features"])
        if gdf.crs is None:
            gdf.set_crs(crs, inplace=True)
    elif isinstance(data, list):
        # Flat list input
        geometries = []
        attributes = []
        for item in data:
            try:
                x = float(item["x"])
                y = float(item["y"])
                point = Point(x, y)
                props = {k: v for k, v in item.items() if k not in ("x", "y")}
                geometries.append(point)
                attributes.append(props)
            except (KeyError, ValueError):
                print(f"Skipping invalid entry: {item}")
        gdf = gpd.GeoDataFrame(attributes, geometry=geometries, crs=crs)
    else:
        raise ValueError("Unrecognized JSON format.")

    gdf.to_file(output_gpkg_path, layer=layer_name, driver="GPKG")
    print(f"Saved {len(gdf)} features to '{output_gpkg_path}', layer '{layer_name}'")

import json
import csv
from shapely.geometry import box, mapping

def bboxes_to_geojson(input_path, output_path, input_format="csv", crs=None):
    """
    Reads bounding boxes from a CSV or JSON file and writes them as rectangle features in GeoJSON.

    Parameters:
        input_path (str): Path to input CSV or JSON file.
        output_path (str): Path to output GeoJSON file.
        input_format (str): 'csv' or 'json' (default 'csv').
        crs (dict or None): Optional CRS dictionary to include in GeoJSON.
    """
    bboxes = []

    if input_format == "csv":
        with open(input_path, newline='') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                bboxes.append(row)
    elif input_format == "json":
        with open(input_path) as f:
            bboxes = json.load(f)
    else:
        raise ValueError("input_format must be 'csv' or 'json'")

    features = []
    for i, bbox in enumerate(bboxes):
        try:
            xmin = float(bbox["xmin"])
            ymin = float(bbox["ymin"])
            xmax = float(bbox["xmax"])
            ymax = float(bbox["ymax"])
            geometry = mapping(box(xmin, ymin, xmax, ymax))

            # Keep other fields as properties
            properties = {k: v for k, v in bbox.items() if k not in ("xmin", "ymin", "xmax", "ymax")}

            features.append({
                "type": "Feature",
                "geometry": geometry,
                "properties": properties
            })
        except (ValueError, KeyError) as e:
            print(f"Skipping row {i} due to error: {e}")

    geojson = {
        "type": "FeatureCollection",
        "features": features
    }

    if crs:
        geojson["crs"] = crs

    with open(output_path, "w") as f:
        json.dump(geojson, f, indent=2)

    print(f"Saved {len(features)} rectangle features to '{output_path}'")



def csv_to_json_points(input_csv_path, output_json_path, x_column="x", y_column="y"):
    """
    Reads points from a CSV file and writes them to a flat JSON file.
    
    Parameters:
        input_csv_path (str): Path to input CSV file.
        output_json_path (str): Path to output JSON file.
        x_column (str): The name of the column containing the x-coordinate (default 'x').
        y_column (str): The name of the column containing the y-coordinate (default 'y').
    """
    points = []
    
    with open(input_csv_path, mode="r") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            point = {
                "x": float(row[x_column]),
                "y": float(row[y_column]),
                "id": row.get("id", row.get("no", None)),  # Optional identifier
            }
            # Add other attributes as they are in the CSV file
            for key, value in row.items():
                if key not in (x_column, y_column, "id", "no"):
                    point[key] = value
            points.append(point)

    # Write points to a flat JSON file
    with open(output_json_path, mode="w") as jsonfile:
        json.dump(points, jsonfile, indent=2)

    print(f"Saved {len(points)} points to '{output_json_path}'")

#---------------------------------------------------------------------------------

def generate_geojson_from_gridfile(txt_path, geojson_path, crs="EPSG:4326"):

    def parse_line_value(line):
        """Return the first token before any comment."""
        return line.split('#')[0].strip().split()[0]
    with open(txt_path, "r") as f:
        lines = [line.strip() for line in f if line.strip()]

    # Skip initial comment block (lines starting with #)
    data_start = 0
    while lines[data_start].startswith("#"):
        data_start += 1

    # Parse global values
    global_var_1 = float(lines[data_start].split()[0])  # num_fgmax_val (ignored)
    global_var_2 = int(lines[data_start + 1].split()[0])  # number of grids
    i = data_start + 2

    features = []

    for _ in range(global_var_2):
        fgno = int(parse_line_value(lines[i])); i += 1
        tstart_max = float(parse_line_value(lines[i])); i += 1
        tend_max = float(parse_line_value(lines[i])); i += 1
        dt_check = float(parse_line_value(lines[i])); i += 1
        min_level_check = int(parse_line_value(lines[i])); i += 1
        arrival_tol = float(parse_line_value(lines[i])); i += 1
        interp_method = int(parse_line_value(lines[i])); i += 1
        point_style = int(parse_line_value(lines[i])); i += 1

        nx, ny = map(int, lines[i].split()); i += 1
        x1, y1 = map(float, lines[i].split()); i += 1
        x2, y2 = map(float, lines[i].split()); i += 1

        dx = (x2 - x1) / nx
        dy = (y2 - y1) / ny

        # Create rectangle polygon (must close ring)
        coords = [[x1, y1], [x2, y1], [x2, y2], [x1, y2], [x1, y1]]
        polygon = Polygon(coords)

        props = {
            "fgno": fgno,
            "nx": nx,
            "ny": ny,
            "dx": dx,
            "dy": dy,
            "tstart_max": tstart_max,
            "tend_max": tend_max,
            "dt_check": dt_check,
            "arrival_tol": arrival_tol,
            "min_level_check": min_level_check,
            "interp_method": interp_method,
            "point_style": point_style
        }

        features.append({"geometry": polygon, "properties": props})

    gdf = gpd.GeoDataFrame.from_features(features, crs=crs)
    gdf.to_file(geojson_path, driver="GeoJSON")
    print(f"Saved {len(gdf)} grids to {geojson_path}")

#--------------------------------------------------------------------

def generate_fgmax_gis(infile, outfilename, crs="EPSG:4326"):
    with open(infile, "r") as f:
        lines = [line.strip() for line in f if line.strip()]

    # Skip header block
    i = 0
    while lines[i].startswith("#"):
        i += 1

    def extract_numeric_value(line):
        return float(line.split()[0])  # takes first token

    def parse_line_value(line):
        """Return the first token before any comment."""
        return line.split('#')[0].strip().split()[0]


    num_fgmax_val = int(extract_numeric_value(lines[i])); i += 1
    num_grids = int(extract_numeric_value(lines[i])); i += 1

    records = []
    geometries = []

    for _ in range(num_grids):
        fgno = int(parse_line_value(lines[i])); i += 1
        tstart_max = float(parse_line_value(lines[i])); i += 1        
        tend_max = float(parse_line_value(lines[i])); i += 1
        dt_check = float(parse_line_value(lines[i])); i += 1
        min_level_check = int(parse_line_value(lines[i])); i += 1
        arrival_tol = float(parse_line_value(lines[i])); i += 1
        interp_method = int(parse_line_value(lines[i])); i += 1
        point_style = int(parse_line_value(lines[i])); i += 1

        nx, ny = map(int, lines[i].split('#')[0].strip().split()); i += 1
        x1, y1 = map(float, lines[i].split('#')[0].strip().split()); i += 1
        x2, y2 = map(float, lines[i].split('#')[0].strip().split()); i += 1

        dx = (x2 - x1) / nx
        dy = (y2 - y1) / ny

        geometry = Polygon([
            [x1, y1], [x2, y1], [x2, y2], [x1, y2], [x1, y1]
        ])
        geometries.append(geometry)

        record = {
            "fgno": fgno,
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "nx": nx,
            "ny": ny,
            "dx": dx,
            "dy": dy,
            "tstart_max": tstart_max,
            "tend_max": tend_max,
            "dt_check": dt_check,
            "min_level_check": min_level_check,
            "arrival_tol": arrival_tol,
            "interp_method": interp_method,
            "point_style": point_style
        }   

        records.append(record)

    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(records, geometry=geometries, crs=crs)

    # Save to GeoJSON
    gdf.to_file(f"{outfilename}.geojson", driver="GeoJSON")

    # Save to GeoPackage
    gdf.to_file(f"{outfilename}.gpkg", driver="GPKG", layer="grids")

    # Save to CSV (attributes only)
    gdf.drop(columns="geometry").to_csv(f"{outfilename}.csv", index=False)

    # Save to flat JSON (no geometry)
    with open(f"{outfilename}.json", "w") as jf:
        json.dump(records, jf, indent=2)

    print(f"Saved GeoJSON, GPKG, CSV, and JSON to prefix '{outfilename}'")

#------------------------------------------------------------------------

def generate_fgout_gis(infile, outfilename, crs="EPSG:4326"):
    with open(infile, 'r') as f:
        lines = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    i = 0
    num_grids = int(lines[i].split('=')[0].strip()); i += 1
    records = []
    geometries = []

    for _ in range(num_grids):
        fgno = int(lines[i].split('#')[0].strip()); i += 1
        output_style = int(lines[i].split('#')[0].strip()); i += 1
        nout = int(lines[i].split('#')[0].strip()); i += 1
        tstart = float(lines[i].split('#')[0].strip()); i += 1
        tend = float(lines[i].split('#')[0].strip()); i += 1
        point_style = int(lines[i].split('#')[0].strip()); i += 1
        output_format = int(lines[i].split('#')[0].strip()); i += 1
        nx, ny = map(int, lines[i].split('#')[0].strip().split()); i += 1
        x1, y1 = map(float, lines[i].split('#')[0].strip().split()); i += 1
        x2, y2 = map(float, lines[i].split('#')[0].strip().split()); i += 1
        q_out_vars = list(map(int, lines[i].split('#')[0].strip().split())); i += 1

        dx = (x2 - x1) / nx
        dy = (y2 - y1) / ny

        record = {
            "fgno": fgno,
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "nx": nx,
            "ny": ny,
            "dx": dx,
            "dy": dy,
            "output_style": output_style,
            "nout": nout,
            "tstart": tstart,
            "tend": tend,
            "point_style": point_style,
            "output_format": output_format,
            "q_out_vars": q_out_vars
        }

        records.append(record)
        geometries.append(box(x1, y1, x2, y2))

    gdf = gpd.GeoDataFrame(records, geometry=geometries, crs=crs)

    # Write GeoJSON
    gdf.to_file(f"{outfilename}.geojson", driver="GeoJSON")

    # Write GPKG
    gdf.to_file(f"{outfilename}.gpkg", layer="grids", driver="GPKG")

    # Write CSV with preferred column order
    preferred_order = [
        "fgno", "x1", "y1", "x2", "y2", "nx", "ny", "dx", "dy",
        "output_style", "nout", "tstart", "tend", "point_style", "output_format", "q_out_vars"
    ]
    gdf[preferred_order].to_csv(f"{outfilename}.csv", index=False)

    # Write flat JSON
    with open(f"{outfilename}.json", 'w') as f_json:
        json.dump(records, f_json, indent=2)

    print(f"Saved GeoJSON, GPKG, CSV, and JSON to prefix '{outfilename}'")

#---------------------------------------------------------------------------
def generate_gauge_gis(infile, outfilename, crs="EPSG:4326"):
    input_path = Path(infile)
    outfilename = Path(outfilename)

    with open(input_path, "r") as f:
        lines = f.readlines()

    # Skip comment block and read the number of gauges
    i = 0
    while i < len(lines) and (lines[i].strip().startswith("#") or not lines[i].strip()):
        i += 1

    if i >= len(lines):
        raise ValueError("gauges.data has no non-comment lines with number of gauges.")

    num_gauges = int(lines[i].split()[0])
    i += 1

    # If there are no gauges, return an empty GeoDataFrame and skip file output
    if num_gauges == 0:
        print(f"No gauges found in '{infile}'. Skipping gauge GIS outputs.")
        gdf_empty = gpd.GeoDataFrame(
            {"id": [], "x": [], "y": [], "tstart": [], "tend": []},
            geometry=gpd.GeoSeries([], crs=crs),
            crs=crs,
        )
        return gdf_empty

    # Read gauge point data
    points = []
    for _ in range(num_gauges):
        parts = lines[i].split()
        gauge_id = int(parts[0])
        x = float(parts[1])
        y = float(parts[2])
        tstart = float(parts[3])
        tend = float(parts[4])
        points.append({
            "id": gauge_id,
            "x": x,
            "y": y,
            "tstart": tstart,
            "tend": tend,
            "geometry": Point(x, y)
        })
        i += 1

    gdf = gpd.GeoDataFrame(points, geometry="geometry", crs=crs)

    # Write GeoJSON
    gdf.to_file(outfilename.with_suffix(".geojson"), driver="GeoJSON")

    # Write GPKG
    gdf.to_file(outfilename.with_suffix(".gpkg"), layer="points", driver="GPKG")

    # Write CSV
    gdf.drop(columns="geometry").to_csv(outfilename.with_suffix(".csv"), index=False)

    # Write flat JSON
    flat_json = gdf.drop(columns="geometry").to_dict(orient="records")
    with open(outfilename.with_suffix(".json"), "w") as f:
        json.dump(flat_json, f, indent=2)

    print(f"Saved GeoJSON, GPKG, CSV, and JSON to prefix '{outfilename}'")

    return gdf



#-----------------------------------------------------------------------------

def generate_gauge_gis_deprecate(infile, outfilename, crs="EPSG:4326"):
    input_path = Path(infile)
    outfilename = Path(outfilename)

    with open(input_path, "r") as f:
        lines = f.readlines()

    # Skip comment block and read the number of gauges
    i = 0
    while lines[i].strip().startswith("#") or not lines[i].strip():
        i += 1

    num_gauges = int(lines[i].split()[0])
    i += 1

    # Read gauge point data
    points = []
    for _ in range(num_gauges):
        parts = lines[i].split()
        gauge_id = int(parts[0])
        x = float(parts[1])
        y = float(parts[2])
        tstart = float(parts[3])
        tend = float(parts[4])
        points.append({
            "id": gauge_id,
            "x": x,
            "y": y,
            "tstart": tstart,
            "tend": tend,
            "geometry": Point(x, y)
        })
        i += 1

    gdf = gpd.GeoDataFrame(points, crs=crs)

    # Write GeoJSON
    gdf.to_file(outfilename.with_suffix(".geojson"), driver="GeoJSON")

    # Write GPKG
    gdf.to_file(outfilename.with_suffix(".gpkg"), layer="points", driver="GPKG")

    # Write CSV
    gdf.drop(columns="geometry").to_csv(outfilename.with_suffix(".csv"), index=False)

    # Write flat JSON
    flat_json = gdf.drop(columns="geometry").to_dict(orient="records")
    with open(outfilename.with_suffix(".json"), "w") as f:
        json.dump(flat_json, f, indent=2)

    print(f"Saved GeoJSON, GPKG, CSV, and JSON to prefix '{outfilename}'")

    return gdf

#----------------------------------------------------------------------


def generate_flagregions_gis(infile, outfilename, crs="EPSG:32610"):
    with open(infile, 'r') as f:
        lines = [line.strip() for line in f if line.strip()]

    regions = []
    i = 0
    while i < len(lines):
        if "=:" in lines[i] and "name" in lines[i]:
            name = lines[i].split('=')[0].strip().strip("'"); i += 1
            minlevel = int(lines[i].split('=')[0].strip()); i += 1
            maxlevel = int(lines[i].split('=')[0].strip()); i += 1
            t1 = float(lines[i].split('=')[0].strip()); i += 1
            t2 = float(lines[i].split('=')[0].strip()); i += 1
            spatial_region_type = int(lines[i].split('=')[0].strip()); i += 1
            coords_line = lines[i].split('=')[0].strip(); i += 1
            xmin, xmax, ymin, ymax = map(float, coords_line.split())

            geometry = box(xmin, ymin, xmax, ymax)
            regions.append({
                "xmin": xmin,
                "xmax": xmax,
                "ymin": ymin,
                "ymax": ymax,
                "name": name,
                "minlevel": minlevel,
                "maxlevel": maxlevel,
                "t1": t1,
                "t2": t2,
                "spatial_region_type": spatial_region_type,
                "geometry": geometry
            })
        else:
            i += 1

    gdf = gpd.GeoDataFrame(regions, crs=crs)

    base = Path(outfilename)
    gdf.to_file(base.with_suffix(".geojson"), driver="GeoJSON")
    gdf.to_file(base.with_suffix(".gpkg"), layer="regions", driver="GPKG")
    gdf.drop(columns="geometry").to_csv(base.with_suffix(".csv"), index=False)
    gdf.drop(columns="geometry").to_json(base.with_suffix(".json"), orient="records", indent=2)

    print(f"Saved GeoJSON, GPKG, CSV, and JSON to prefix '{outfilename}'")

#----------------------------------------------------------------
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import Affine

import rasterio
from rasterio.enums import Resampling
import numpy as np

def resample_to_square(input_file, output_file, cellsize):
    with rasterio.open(input_file) as src:
        # Get metadata for input file
        transform = src.transform
        width, height = src.width, src.height
        crs = src.crs
        nodata = src.nodata
        dtype = src.dtypes[0]
        
        # Create a new transform that matches the new cell size
        new_transform = rasterio.Affine(
            cellsize, 0, src.bounds.left,
            0, -cellsize, src.bounds.top
        )

        # Calculate the new width and height of the output raster
        new_width = int((src.bounds.right - src.bounds.left) / cellsize)
        new_height = int((src.bounds.top - src.bounds.bottom) / cellsize)

        # Open the output raster for writing
        with rasterio.open(
            output_file, 'w',
            driver='GTiff',
            height=new_height, width=new_width,
            count=src.count,  # Keep the same number of bands
            dtype=dtype,
            crs=crs,
            transform=new_transform,
            nodata=nodata
        ) as dst:
            # Iterate over all the bands
            for i in range(1, src.count + 1):
                band_data = src.read(i)  # Read the data from the i-th band

                # Resample the data (this could be using Resampling.nearest, Resampling.bilinear, etc.)
                resampled_data = band_data  # Adjust resampling logic as needed

                # Write the resampled data to the output file
                dst.write(resampled_data, i)

    print(f"Resampling complete! Output saved to: {output_file}")

#----------------------------------------------------------
import rasterio
from rasterio.enums import Resampling

def rename_geotiff_bands(input_tif, output_tif, band_names):
    """
    Rename the bands in a GeoTIFF and save the result to a new file.
    
    Parameters:
    - input_tif (str): Path to the input multi-band GeoTIFF file.
    - output_tif (str): Path to the output GeoTIFF with renamed bands.
    - band_names (list): List of strings containing new names for each band.
    """
    
    with rasterio.open(input_tif) as src:
        # Read the metadata of the input GeoTIFF
        metadata = src.meta
        band_count = src.count
        
        # Ensure the number of band names matches the number of bands
        if len(band_names) != band_count:
            raise ValueError(f"Number of band names ({len(band_names)}) does not match the number of bands ({band_count}).")
        
        # Add the band names to the metadata
        metadata['band_names'] = band_names
        
        # Create a new GeoTIFF to write the updated bands
        with rasterio.open(output_tif, 'w', **metadata) as dst:
            for i in range(1, band_count + 1):
                band_data = src.read(i)
                dst.write(band_data, i)
    
    print(f"GeoTIFF with renamed bands saved as {output_tif}")

# Example usage
#input_tif = "input_multiband.tif"
#output_tif = "output_renamed_bands.tif"
#band_names = ["Band_1_New", "Band_2_New", "Band_3_New"]

#rename_geotiff_bands(input_tif, output_tif, band_names)

#------------------------------------------------------------------------
import rasterio

def export_single_band(input_tif, output_tif, band_index=1, band_name=None):
    """
    Extract a single band and write it to a new GeoTIFF with an optional band name.

    Parameters:
    - input_tif (str): Path to the input multiband GeoTIFF.
    - output_tif (str): Path for the output single-band GeoTIFF.
    - band_index (int): 1-based band index to extract.
    - band_name (str): Optional name for the output band.
    """
    with rasterio.open(input_tif) as src:
        band = src.read(band_index)
        profile = src.profile
        profile.update(count=1)

        with rasterio.open(output_tif, 'w', **profile) as dst:
            dst.write(band, 1)
            if band_name:
                dst.set_band_description(1, band_name)

def griddata2gtif(
    X,
    Y,
    Q,
    outputfile,
    nodata_value_in=9999.0,
    nodata_value_out=9999.0,
    epsg=None,
    compress=None,
    band_names=None,
    tag_dict=None,
):
    """
    Convert gridded data to a GeoTIFF with optional band descriptions and global tags.

    Parameters:
        X, Y : 2D arrays of grid cell centers
        Q : 3D array of shape (meqn, nrows, ncols)
        outputfile : str, output .tif path
        nodata_value_in : float, value in Q to treat as nodata
        nodata_value_out : float, value to write as nodata in the GeoTIFF
        epsg : int or None, CRS EPSG code
        compress : str or None, compression type (e.g., 'deflate')
        band_names : list of str, names for each band (optional)
        tag_dict : dict, global metadata tags (optional)
    """
    try:
        import rasterio
        import rasterio.crs
        import rasterio.transform
    except ImportError:
        raise ImportError("rasterio needed for griddata2gtif")

    nrows = len(X[:, 0])
    ncols = len(X[0, :])
    meqn = Q.shape[0]
    xllcc = X[0, 0]
    yllcc = Y[-1, 0]
    xuppercc = X[0, -1]
    yuppercc = Y[0, 0]

    if yuppercc < yllcc:
        print("geotools.topotools.griddata2gtif:")
        print("ERROR: griddata is not in the proper format: Y[0,0] < Y[-1,0]")
        print("Matrix Y should advance from north to south rowwise.")

    cellsizeX = (xuppercc - xllcc) / (ncols - 1)
    cellsizeY = (yuppercc - yllcc) / (nrows - 1)

    out_profile = {
        "transform": rasterio.transform.from_bounds(
            xllcc - cellsizeX / 2,
            yllcc - cellsizeY / 2,
            xuppercc + cellsizeX / 2,
            yuppercc + cellsizeY / 2,
            ncols,
            nrows,
        ),
        "height": nrows,
        "width": ncols,
        "dtype": "float32",
        "count": meqn,
        "driver": "GTiff",
        "nodata": nodata_value_out,
    }

    if epsg is not None:
        out_profile["crs"] = rasterio.crs.CRS.from_epsg(epsg)

    if compress:
        out_profile["compress"] = compress
        print(f"Compressing GeoTIFF with '{compress}'")

    if abs(cellsizeX - cellsizeY) > 1.0e-9:
        print("WARNING: cellsize is not uniform in x and y")
        print(f"cellsize X: {cellsizeX}")
        print(f"cellsize Y: {cellsizeY}")

    with rasterio.open(outputfile, "w", **out_profile) as dst:
        for i in range(meqn):
            band = i + 1
            vals = Q[i, :, :].reshape((nrows, ncols)).astype("float32")

            if nodata_value_in != nodata_value_out:
                vals[vals == nodata_value_in] = nodata_value_out

            dst.write(vals, band)

            if band_names and i < len(band_names):
                dst.set_band_description(band, band_names[i])
                # Optional: add band-level tags (extend as needed)
                # dst.update_tags(band=band, quantity=band_names[i])

        if tag_dict:
            dst.update_tags(**tag_dict)

    print(f"Saved GeoTIFF with {meqn} bands to '{outputfile}'")


def create_fgmax_tag_dict(run_id, model="DClaw", clawhash=None, dclawhash=None, geoclawhash=None):
    return {
        "model": model,
        "run_id": run_id,
        "created_by": "make_fgmax_tif.py",
        "grid_size": f"{grid[0]}x{grid[1]}" if grid else "",
    }

