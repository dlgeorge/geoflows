import json
import csv
import geopandas as gpd
from shapely.geometry import Point, mapping, box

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

