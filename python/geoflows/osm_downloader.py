
import os
import osmnx as ox
import geopandas as gpd
from shapely.geometry import box
import inspect

OVERPASS_SERVERS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass-api.de/api/interpreter"
]

# Check whether the 'server' keyword is supported by graph_from_bbox
USE_SERVER_KWARG = 'server' in inspect.signature(ox.graph.graph_from_bbox).parameters

def try_with_fallback(func, name="task", *args, **kwargs):
    last_exception = None
    for server in OVERPASS_SERVERS:
        print(f"🔄 Trying Overpass server for {name}: {server}")
        if USE_SERVER_KWARG:
            kwargs["server"] = server
        else:
            ox.settings.overpass_endpoint = server
        try:
            result = func(*args, **kwargs)
            print(f"✅ {name.capitalize()} succeeded with: {server}")
            return result
        except Exception as e:
            print(f"❌ Server {server} failed during {name}: {e}")
            last_exception = e
    raise RuntimeError(f"All Overpass servers failed for {name}") from last_exception

def download_osm_data(
    place_name=None,
    north=None, south=None, east=None, west=None,
    output_folder="osm_data",
    highway_filter=None,
    include_waterways=True,
    clip_to_bbox=True
):
    os.makedirs(output_folder, exist_ok=True)

    if place_name:
        print(f"Geocoding: {place_name}")
        gdf = ox.geocoder.geocode_to_gdf(place_name)
        bounds = gdf.total_bounds
        west, south, east, north = bounds
        bbox_geom = gdf.geometry.iloc[0]
        print(f"📍 Bounding box resolved:")
        print(f"   West : {west}")
        print(f"   South: {south}")
        print(f"   East : {east}")
        print(f"   North: {north}")
    elif all(v is not None for v in [north, south, east, west]):
        bbox_geom = box(west, south, east, north)
    else:
        raise ValueError("Specify either place_name or full bounding box (north/south/east/west).")

    bbox = (north, south, east, west)

    ox.settings.use_cache = False
    ox.settings.retry_on_empty = False
    ox.settings.overpass_rate_limit = False
    ox.settings.timeout = 60
    ox.settings.log_console = True

    try:
        print("📦 Downloading roads...")
        G = try_with_fallback(ox.graph.graph_from_bbox, "roads", bbox=bbox, network_type='drive')
        edges = ox.graph.graph_to_gdfs(G, nodes=False, edges=True)
        roads = edges[['geometry', 'highway', 'name']].copy()

        if highway_filter:
            roads = roads[roads['highway'].isin(highway_filter)]

        if clip_to_bbox:
            roads = gpd.clip(roads, bbox_geom)

        if not roads.empty:
            print(f"✅ Roads: {len(roads)} features")
            roads.to_file(os.path.join(output_folder, "roads.shp"))
        else:
            print("⚠️ No roads to export.")
    except Exception as e:
        print(f"⚠️ Skipping roads due to error: {e}")

    if include_waterways:
        try:
            print("📦 Downloading waterways...")
            tags = {'waterway': True}
            waterways = try_with_fallback(ox.features.features_from_bbox, "waterways", bbox=bbox, tags=tags)
            waterways = waterways[waterways.geometry.type.isin(['LineString', 'MultiLineString'])]
            waterways = waterways[waterways.geometry.notnull() & waterways.is_valid]

            if clip_to_bbox:
                waterways = gpd.clip(waterways, bbox_geom)

            if not waterways.empty:
                print(f"✅ Waterways: {len(waterways)} features")
                waterways.to_file(os.path.join(output_folder, "waterways.shp"))
            else:
                print("⚠️ No waterways to export.")
        except Exception as e:
            print(f"⚠️ Skipping waterways due to error: {e}")

    print("🏁 Done. Check output folder for results.")
