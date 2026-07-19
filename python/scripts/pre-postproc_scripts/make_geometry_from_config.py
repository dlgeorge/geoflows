from pathlib import Path
import argparse

from geoflows.gis_tools.geometry_from_config import (
    export_run_geometries_from_config,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "run_dir",
        nargs="?",
        default=".",
        help="Directory containing provenance/run_config.json",
    )
    parser.add_argument(
        "--crs",
        default="EPSG:26910",
        help="CRS assigned to exported geometry",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Output directory; default is <run_dir>/geometry",
    )
    args = parser.parse_args()

    run_dir = Path(args.run_dir).resolve()

    if args.out_dir is None:
        out_dir = run_dir / "geometry"
    else:
        out_dir = Path(args.out_dir).resolve()

    written = export_run_geometries_from_config(
        run_dir,
        out_dir=out_dir,
        crs=args.crs,
        gpkg_name="run_geometry.gpkg",
    )

    print(f"Wrote geometry products to {written['out_dir']}")
    print(f"GeoPackage: {written['gpkg']}")

    for layer_name in written["layers"]:
        print(f"  {layer_name}")


if __name__ == "__main__":
    main()