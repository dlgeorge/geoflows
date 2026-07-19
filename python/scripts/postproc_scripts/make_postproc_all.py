#!/usr/bin/env python3
"""
make_postproc.py

Create postprocessing products for a completed D-Claw/GeoClaw run.

PURPOSE
-------

This script postprocesses an execution directory such as:

    _output_2026-03-13_UTC-2037_COMPLETE

Products are written under:

    postproc/runID-<run_id>/

The script can create:

    geometry/             GIS geometry reconstructed from the exact *.data
                          files preserved with the execution
    fgmax/                multiband fgmax GeoTIFFs
    arrivaltimes/         arrival-time GeoTIFFs
    maxdepths/            maximum-depth GeoTIFFs
    gauges/discharge/     gauge-transect discharge products

The geometry step intentionally regenerates the geometry from the *.data files
inside the selected execution directory. This ensures that the geometry stored
under a runID represents the exact simulation configuration used for that run,
even if files in the main simulation directory were later edited.

USAGE
-----

Auto-detect the latest local _output_* run directory:

    python make_postproc.py

Specify a run directory:

    python make_postproc.py \
        --run-dir _output_2026-03-13_UTC-2037_COMPLETE

Create geometry and fgmax products, which are enabled by default:

    python make_postproc.py

Skip geometry:

    python make_postproc.py --no-geometry

Skip fgmax and create only geometry:

    python make_postproc.py --no-fgmax

Create gauge discharge products:

    python make_postproc.py \
        --do-gauges \
        --transect-ids 42 43

If --do-gauges is set and --transect-ids is omitted, transect IDs are
auto-discovered from --transects-path.

GEOMETRY WORKFLOW
-----------------

For the selected execution directory, the script:

1. Calls write_run_config_json() on the run directory.
2. Parses the exact *.data files archived with that execution.
3. Writes provenance/run_config.json inside the run directory.
4. Calls run_geometry().
5. Writes the combined GeoPackage and optional sidecars to:

       postproc/runID-<run_id>/geometry/

The combined file is:

    simulation_geometry.gpkg

It may contain multiple named layers such as domain, flagregions, fgmax_grids,
and fgout_grids. Optional per-layer GeoJSON, CSV, and JSON files are written in
the same directory.

OUTPUT
------

Typical output structure:

    postproc/
      runID-<run_id>/
        geometry/
          simulation_geometry.gpkg
          domain.geojson
          flagregions.geojson
          fgmax_grids.geojson
          ...
          simulation_geometry_receipt.json
        fgmax/
        arrivaltimes/
        maxdepths/
        gauges/
          discharge/

NOTES
-----

- Geometry and fgmax processing are enabled by default.
- Gauge-discharge processing is disabled by default.
- Current geoflows behavior determines which geometry layers are supported.
- In the current geometry exporter, gauges may remain empty until gauge
  parsing is implemented in geometry_from_config.py.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from geoflows.gis_tools.postproc_utils import (
    discover_transect_ids,
    find_run_dir,
    parse_run_id,
)
from geoflows.gis_tools.run_fgmax import run_fgmax
from geoflows.gis_tools.run_gauges import run_gauges
from geoflows.gis_tools.run_geometry import run_geometry
from geoflows.provenance_tools.config import write_run_config_json


def make_postproc(
    *,
    run_dir: Path | str,
    postproc_root: Path | str = "postproc",
    crs: str = "EPSG:26910",
    include_raw_config: bool = True,
    geometry_formats: tuple[str, ...] = ("gpkg", "geojson", "csv", "json"),
    geometry_gpkg_name: str = "simulation_geometry.gpkg",
    gauge_time_col: int = 1,
    gauge_h_col: int = 2,
    gauge_hu_col: int = 3,
    gauge_hv_col: int = 4,
    gauge_hm_col: int = 5,
    gauge_hmin: float = 0.0,
    compress: str = "zstd",
    zstd_level: int = 9,
    blocksize: int = 256,
    arrival_nodata: float = -9999.0,
    mask_by_wetness: bool = True,
    mask_time_bands: bool = True,
    mask_min_h: bool = False,
    split_all_fgmax_bands: bool = False,
    do_geometry: bool = True,
    do_fgmax: bool = True,
    do_gauges: bool = False,
    transects_path: Path | str = "geometry/transects.gpkg",
    transects_layer: str = "transects",
    transect_ids: list[int] | None = None,
    verbose: bool = True,
) -> Path:
    run_dir = Path(run_dir).resolve()
    postproc_root = Path(postproc_root).resolve()
    transects_path = Path(transects_path).resolve()

    if not run_dir.is_dir():
        raise FileNotFoundError(f"run_dir does not exist: {run_dir}")

    run_id = parse_run_id(run_dir)
    run_postproc_dir = postproc_root / f"runID-{run_id}"

    geometry_dir = run_postproc_dir / "geometry"
    fgmax_dir = run_postproc_dir / "fgmax"
    arrival_dir = run_postproc_dir / "arrivaltimes"
    maxdepth_dir = run_postproc_dir / "maxdepths"
    discharge_dir = run_postproc_dir / "gauges" / "discharge"

    if do_geometry:
        geometry_dir.mkdir(parents=True, exist_ok=True)

        run_config_path = write_run_config_json(
            run_dir,
            include_raw=include_raw_config,
        )

        written = run_geometry(
            run_dir=run_dir,
            out_dir=geometry_dir,
            run_id=run_id,
            gpkg_name=geometry_gpkg_name,
            formats=geometry_formats,
            crs=crs,
            verbose=verbose,
        )

        receipt = {
            "run_id": run_id,
            "run_directory": str(run_dir),
            "run_config": str(run_config_path),
            "geometry_directory": str(geometry_dir),
            "gpkg": str(geometry_dir / geometry_gpkg_name),
            "formats": sorted(set(geometry_formats)),
            "crs": crs,
            "include_raw": include_raw_config,
            "layers": sorted((written.get("layers") or {}).keys()),
            "created_utc": datetime.now(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
        }

        receipt_path = geometry_dir / "simulation_geometry_receipt.json"
        receipt_path.write_text(
            json.dumps(receipt, indent=2) + "\n",
            encoding="utf-8",
        )

    if do_fgmax:
        for directory in (fgmax_dir, arrival_dir, maxdepth_dir):
            directory.mkdir(parents=True, exist_ok=True)

        run_fgmax(
            run_dir=run_dir,
            out_dir=fgmax_dir,
            run_id=run_id,
            crs=crs,
            compress=compress,
            zstd_level=zstd_level,
            blocksize=blocksize,
            arrival_nodata=arrival_nodata,
            mask_by_wetness=mask_by_wetness,
            mask_time_bands=mask_time_bands,
            mask_min_h=mask_min_h,
            verbose=verbose,
            split_bands=split_all_fgmax_bands,
            split_dir_by_fgno=True,
            include_band_index=True,
            export_named_bands={
                "arrival time": arrival_dir,
                "max(h)": maxdepth_dir,
            },
        )

    if do_gauges:
        if not transect_ids:
            transect_ids = discover_transect_ids(
                transects_path,
                layer=transects_layer,
            )
            if verbose:
                print(f"[make_postproc] discovered transect_ids: {transect_ids}")

        discharge_dir.mkdir(parents=True, exist_ok=True)

        run_gauges(
            run_dir=run_dir,
            out_dir=discharge_dir,
            run_id=run_id,
            transect_ids=transect_ids,
            transects_path=transects_path,
            layer=transects_layer,
            time_col=gauge_time_col,
            h_col=gauge_h_col,
            hu_col=gauge_hu_col,
            hv_col=gauge_hv_col,
            hm_col=gauge_hm_col,
            hmin=gauge_hmin,
            verbose=verbose,
        )

    if verbose:
        print(f"[make_postproc] run_id: {run_id}")
        print(f"[make_postproc] run_postproc_dir: {run_postproc_dir}")
        if do_geometry:
            print(f"[make_postproc] geometry_dir: {geometry_dir}")
        if do_fgmax:
            print(f"[make_postproc] fgmax_dir: {fgmax_dir}")
            print(f"[make_postproc] arrival_dir: {arrival_dir}")
            print(f"[make_postproc] maxdepth_dir: {maxdepth_dir}")
        if do_gauges:
            print(f"[make_postproc] discharge_dir: {discharge_dir}")

    return run_postproc_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Create geometry, fgmax, and optional gauge products for a "
            "D-Claw/GeoClaw execution."
        )
    )

    parser.add_argument(
        "--run-dir",
        type=Path,
        default=None,
        help=(
            "Path to an _output_*_COMPLETE or _FAILED directory. "
            "If omitted, auto-detect from --search-dir."
        ),
    )
    parser.add_argument(
        "--search-dir",
        type=Path,
        default=Path("."),
        help="Directory searched when --run-dir is omitted.",
    )
    parser.add_argument(
        "--postproc-root",
        type=Path,
        default=Path("postproc"),
        help="Root under which runID-<run_id> is created.",
    )
    parser.add_argument(
        "--crs",
        default="EPSG:26910",
        help='CRS for geometry and rasters, for example "EPSG:26910".',
    )

    geometry_group = parser.add_mutually_exclusive_group()
    geometry_group.add_argument(
        "--do-geometry",
        dest="do_geometry",
        action="store_true",
        default=True,
        help="Create geometry products from the run *.data files (default).",
    )
    geometry_group.add_argument(
        "--no-geometry",
        dest="do_geometry",
        action="store_false",
        help="Skip geometry products.",
    )

    raw_group = parser.add_mutually_exclusive_group()
    raw_group.add_argument(
        "--include-raw-config",
        dest="include_raw_config",
        action="store_true",
        default=True,
        help="Include raw *.data text in run_config.json (default).",
    )
    raw_group.add_argument(
        "--no-include-raw-config",
        dest="include_raw_config",
        action="store_false",
        help="Do not include raw *.data text in run_config.json.",
    )

    parser.add_argument(
        "--geometry-formats",
        nargs="+",
        default=["gpkg", "geojson", "csv", "json"],
        choices=["gpkg", "geojson", "csv", "json"],
        help="Geometry output formats. GPKG is always written by run_geometry.",
    )
    parser.add_argument(
        "--geometry-gpkg-name",
        default="simulation_geometry.gpkg",
        help="Filename for the combined multi-layer geometry GeoPackage.",
    )

    parser.add_argument("--compress", default="zstd")
    parser.add_argument("--zstd-level", type=int, default=9)
    parser.add_argument("--blocksize", type=int, default=256)
    parser.add_argument("--arrival-nodata", type=float, default=-9999.0)

    fgmax_group = parser.add_mutually_exclusive_group()
    fgmax_group.add_argument("--do-fgmax", dest="do_fgmax", action="store_true", default=True)
    fgmax_group.add_argument("--no-fgmax", dest="do_fgmax", action="store_false")

    wet_group = parser.add_mutually_exclusive_group()
    wet_group.add_argument("--mask-by-wetness", dest="mask_by_wetness", action="store_true", default=True)
    wet_group.add_argument("--no-mask-by-wetness", dest="mask_by_wetness", action="store_false")

    time_group = parser.add_mutually_exclusive_group()
    time_group.add_argument("--mask-time-bands", dest="mask_time_bands", action="store_true", default=True)
    time_group.add_argument("--no-mask-time-bands", dest="mask_time_bands", action="store_false")

    min_group = parser.add_mutually_exclusive_group()
    min_group.add_argument("--mask-min-h", dest="mask_min_h", action="store_true", default=False)
    min_group.add_argument("--no-mask-min-h", dest="mask_min_h", action="store_false")

    split_group = parser.add_mutually_exclusive_group()
    split_group.add_argument("--split-all-fgmax-bands", dest="split_all_fgmax_bands", action="store_true", default=False)
    split_group.add_argument("--no-split-all-fgmax-bands", dest="split_all_fgmax_bands", action="store_false")

    gauges_group = parser.add_mutually_exclusive_group()
    gauges_group.add_argument("--do-gauges", dest="do_gauges", action="store_true", default=False)
    gauges_group.add_argument("--no-gauges", dest="do_gauges", action="store_false")

    parser.add_argument(
        "--transects-path",
        type=Path,
        default=Path("geometry/transects.gpkg"),
    )
    parser.add_argument("--transects-layer", default="transects")
    parser.add_argument("--transect-ids", type=int, nargs="+", default=None)
    parser.add_argument("--time-col", type=int, default=1)
    parser.add_argument("--h-col", type=int, default=2)
    parser.add_argument("--hu-col", type=int, default=3)
    parser.add_argument("--hv-col", type=int, default=4)
    parser.add_argument("--hm-col", type=int, default=5)
    parser.add_argument("--gauge-hmin", type=float, default=0.0)

    verbosity_group = parser.add_mutually_exclusive_group()
    verbosity_group.add_argument("--verbose", dest="verbose", action="store_true", default=True)
    verbosity_group.add_argument("--quiet", dest="verbose", action="store_false")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    run_dir = args.run_dir
    if run_dir is None:
        run_dir = find_run_dir(args.search_dir)

    make_postproc(
        run_dir=run_dir,
        postproc_root=args.postproc_root,
        crs=args.crs,
        include_raw_config=args.include_raw_config,
        geometry_formats=tuple(args.geometry_formats),
        geometry_gpkg_name=args.geometry_gpkg_name,
        gauge_time_col=args.time_col,
        gauge_h_col=args.h_col,
        gauge_hu_col=args.hu_col,
        gauge_hv_col=args.hv_col,
        gauge_hm_col=args.hm_col,
        gauge_hmin=args.gauge_hmin,
        compress=args.compress,
        zstd_level=args.zstd_level,
        blocksize=args.blocksize,
        arrival_nodata=args.arrival_nodata,
        mask_by_wetness=args.mask_by_wetness,
        mask_time_bands=args.mask_time_bands,
        mask_min_h=args.mask_min_h,
        split_all_fgmax_bands=args.split_all_fgmax_bands,
        do_geometry=args.do_geometry,
        do_fgmax=args.do_fgmax,
        do_gauges=args.do_gauges,
        transects_path=args.transects_path,
        transects_layer=args.transects_layer,
        transect_ids=args.transect_ids,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()
