
import os
import osmnx as ox
import geopandas as gpd
from shapely.geometry import box

def download_osm_data(
    place_name=None,
    north=None, south=None, east=None, west=None,
    output_folder="osm_data",
    highway_filter=None,
    include_waterways=True,
    clip_to_bbox=True
):
    """
    Download roads and optionally waterways from OpenStreetMap and export as shapefiles.

    Parameters:
    - place_name: string name of a place (e.g., "Mount Baker, Washington, USA")
    - north, south, east, west: bounding box coordinates (if place_name not used)
    - output_folder: directory to store shapefiles
    - highway_filter: list of highway types to keep (e.g., ['primary', 'trunk'])
    - include_waterways: whether to download waterways
    - clip_to_bbox: whether to clip the geometries to the bounding box
    """

    os.makedirs(output_folder, exist_ok=True)

    # Define bounding box
    if place_name:
        # Geocode place to get bounding box
        print(f"Geocoding: {place_name}")
        gdf = ox.geocode_to_gdf(place_name)
        bounds = gdf.total_bounds  # [west, south, east, north]
        west, south, east, north = bounds
        bbox_geom = gdf.geometry.iloc[0]
    elif all(v is not None for v in [north, south, east, west]):
        bbox_geom = box(west, south, east, north)
    else:
        raise ValueError("You must specify either `place_name` or a bounding box with north/south/east/west.")

    ox.settings.use_cache = True
    ox.settings.log_console = True

    # Download roads
    print("Downloading roads...")
    G = ox.graph_from_bbox(north, south, east, west, network_type='drive')
    edges = ox.graph_to_gdfs(G, nodes=False, edges=True)
    roads = edges[['geometry', 'highway', 'name']].copy()

    if highway_filter:
        roads = roads[roads['highway'].isin(highway_filter)]

    if clip_to_bbox:
        roads = gpd.clip(roads, bbox_geom)

    roads.to_file(os.path.join(output_folder, "roads.shp"))

    # Download waterways
    if include_waterways:
        print("Downloading waterways...")
        tags = {'waterway': True}
        waterways = ox.geometries_from_bbox(north, south, east, west, tags)
        waterways = waterways[waterways.geometry.type.isin(['LineString', 'MultiLineString'])]

        if clip_to_bbox:
            waterways = gpd.clip(waterways, bbox_geom)

        waterways.to_file(os.path.join(output_folder, "waterways.shp"))

    print("Export complete.")
