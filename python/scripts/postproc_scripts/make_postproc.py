#!/usr/bin/env python3
"""
make_postproc.py

Create postprocessing products for a D-Claw/GeoClaw run.

USAGE
-----

Run in a directory containing an _output_*_COMPLETE directory:

    python make_postproc.py

Specify a run directory explicitly:

    python make_postproc.py --run-dir _output_2026-03-13_UTC-2037_COMPLETE

Create fgmax products and gauge discharge products:

    python make_postproc.py --do-gauges --transect-ids 42 43

Use a transect GPKG instead of GeoJSON:

    python make_postproc.py \
        --do-gauges \
        --transects-path gis/transects.gpkg \
        --transects-layer transects \
        --transect-ids 42 43

If fgmax products already exist and you only want gauge products:

    python make_postproc.py --no-fgmax --do-gauges

If --do-gauges is set and --transect-ids is omitted, transect IDs are
auto-discovered from --transects-path.

COMMON OPTIONS
--------------

Set output CRS (default: EPSG:26910):

    python make_postproc.py --crs EPSG:26910

Enable export of all fgmax bands:

    python make_postproc.py --split-all-fgmax-bands

Reduce output:

    python make_postproc.py --quiet

Gauge column defaults
---------------------

Gauge discharge defaults assume raw numeric columns:

    level, time, q1, q2, q3, q4, ...

so the defaults are:

    --time-col 1
    --h-col    2
    --hu-col   3
    --hv-col   4
    --hm-col   5

Override these if your gauge file layout differs.

OUTPUT
------

Results are written to:

    postproc/runID-<run_id>/

including:
    - fgmax/              : multiband fgmax GeoTIFFs
    - arrivaltimes/       : arrival time rasters
    - maxdepths/          : max depth rasters
    - gauges/discharge/   : transect discharge products (if enabled)
"""

from __future__ import annotations

import argparse
from pathlib import Path

from geoflows.gis_tools.postproc_utils import (
    discover_transect_ids,
    find_run_dir,
    parse_run_id,
)
from geoflows.gis_tools.run_fgmax import run_fgmax
from geoflows.gis_tools.run_gauges import run_gauges


def make_postproc(
    *,
    run_dir: Path | str,
    postproc_root: Path | str = "postproc",
    crs: str = "EPSG:26910",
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
    do_fgmax: bool = True,
    do_gauges: bool = False,
    transects_path: Path | str = "gis/transects.gpkg",
    transects_layer: str = "transects",
    transect_ids: list[int] | None = None,
    verbose: bool = True,
) -> Path:
    run_dir = Path(run_dir).resolve()
    postproc_root = Path(postproc_root).resolve()
    transects_path = Path(transects_path).resolve()

    if not run_dir.exists():
        raise FileNotFoundError(f"run_dir does not exist: {run_dir}")

    run_id = parse_run_id(run_dir)
    run_postproc_dir = postproc_root / f"runID-{run_id}"

    fgmax_dir = run_postproc_dir / "fgmax"
    arrival_dir = run_postproc_dir / "arrivaltimes"
    maxdepth_dir = run_postproc_dir / "maxdepths"
    discharge_dir = run_postproc_dir / "gauges" / "discharge"

    if do_fgmax:
        for d in (fgmax_dir, arrival_dir, maxdepth_dir):
            d.mkdir(parents=True, exist_ok=True)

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
        if do_fgmax:
            print(f"[make_postproc] fgmax_dir: {fgmax_dir}")
            print(f"[make_postproc] arrival_dir: {arrival_dir}")
            print(f"[make_postproc] maxdepth_dir: {maxdepth_dir}")
        if do_gauges:
            print(f"[make_postproc] discharge_dir: {discharge_dir}")

    return run_postproc_dir


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Create fgmax and gauge postprocessing products for a D-Claw/GeoClaw run."
    )

    p.add_argument(
        "--run-dir",
        type=Path,
        default=None,
        help="Path to _output_*_COMPLETE (or _FAILED) run directory. "
             "If omitted, auto-detect from current directory.",
    )
    p.add_argument(
        "--search-dir",
        type=Path,
        default=Path("."),
        help="Directory to search for _output_* run directories when --run-dir is omitted.",
    )
    p.add_argument(
        "--postproc-root",
        type=Path,
        default=Path("postproc"),
        help="Root directory under which postproc/runID-... will be created.",
    )

    # fgmax options
    p.add_argument(
        "--crs",
        default="EPSG:26910",
        help='Output CRS for fgmax rasters, e.g. "EPSG:26910".',
    )
    p.add_argument(
        "--compress",
        default="zstd",
        help='Compression for GeoTIFFs, e.g. "zstd", "deflate", or "lzw".',
    )
    p.add_argument(
        "--zstd-level",
        type=int,
        default=9,
        help="ZSTD compression level.",
    )
    p.add_argument(
        "--blocksize",
        type=int,
        default=256,
        help="GeoTIFF tile block size.",
    )
    p.add_argument(
        "--arrival-nodata",
        type=float,
        default=-9999.0,
        help="Nodata value for arrival times and masked fgmax outputs.",
    )

    fgmax_group = p.add_mutually_exclusive_group()
    fgmax_group.add_argument(
        "--do-fgmax",
        dest="do_fgmax",
        action="store_true",
        default=True,
        help="Create fgmax products (default).",
    )
    fgmax_group.add_argument(
        "--no-fgmax",
        dest="do_fgmax",
        action="store_false",
        help="Skip fgmax products.",
    )

    wet_group = p.add_mutually_exclusive_group()
    wet_group.add_argument(
        "--mask-by-wetness",
        dest="mask_by_wetness",
        action="store_true",
        default=True,
        help="Mask selected bands where max(h) <= 0 (default).",
    )
    wet_group.add_argument(
        "--no-mask-by-wetness",
        dest="mask_by_wetness",
        action="store_false",
        help="Disable wetness-based masking.",
    )

    time_group = p.add_mutually_exclusive_group()
    time_group.add_argument(
        "--mask-time-bands",
        dest="mask_time_bands",
        action="store_true",
        default=True,
        help="Mask argmax/arrival-time bands where never wet (default).",
    )
    time_group.add_argument(
        "--no-mask-time-bands",
        dest="mask_time_bands",
        action="store_false",
        help="Do not mask time-like bands.",
    )

    min_group = p.add_mutually_exclusive_group()
    min_group.add_argument(
        "--mask-min-h",
        dest="mask_min_h",
        action="store_true",
        default=False,
        help="Also mask min(h) by wetness.",
    )
    min_group.add_argument(
        "--no-mask-min-h",
        dest="mask_min_h",
        action="store_false",
        help="Do not mask min(h) by wetness (default).",
    )

    split_group = p.add_mutually_exclusive_group()
    split_group.add_argument(
        "--split-all-fgmax-bands",
        dest="split_all_fgmax_bands",
        action="store_true",
        default=False,
        help="Also export every fgmax band into fgmax/fgmax####/ directories.",
    )
    split_group.add_argument(
        "--no-split-all-fgmax-bands",
        dest="split_all_fgmax_bands",
        action="store_false",
        help="Do not export all individual fgmax bands (default).",
    )

    # gauge options
    gauges_group = p.add_mutually_exclusive_group()
    gauges_group.add_argument(
        "--do-gauges",
        dest="do_gauges",
        action="store_true",
        default=False,
        help="Create gauge discharge products.",
    )
    gauges_group.add_argument(
        "--no-gauges",
        dest="do_gauges",
        action="store_false",
        help="Skip gauge discharge products (default).",
    )

    p.add_argument(
        "--transects-path",
        type=Path,
        default=Path("gis/transects.gpkg"),
        help="Path to transect geometry file (GeoJSON or GPKG). Default: gis/transects.gpkg",
    )
    p.add_argument(
        "--transects-layer",
        default="transects",
        help="Layer name for GPKG transects file. Default: transects",
    )
    p.add_argument(
        "--transect-ids",
        type=int,
        nargs="+",
        default=None,
        help="Transect IDs for gauge discharge products, e.g. --transect-ids 42 43 44",
    )
    p.add_argument(
        "--time-col",
        type=int,
        default=1,
        help="Zero-based time column in raw gauge files. Default: 1",
    )
    p.add_argument(
        "--h-col",
        type=int,
        default=2,
        help="Zero-based h column in raw gauge files. Default: 2",
    )
    p.add_argument(
        "--hu-col",
        type=int,
        default=3,
        help="Zero-based hu column in raw gauge files. Default: 3",
    )
    p.add_argument(
        "--hv-col",
        type=int,
        default=4,
        help="Zero-based hv column in raw gauge files. Default: 4",
    )
    p.add_argument(
        "--hm-col",
        type=int,
        default=5,
        help="Zero-based hm column in raw gauge files. Default: 5",
    )
    p.add_argument(
        "--gauge-hmin",
        type=float,
        default=0.0,
        help="Wet/dry threshold for gauge discharge calculation. Default: 0.0",
    )

    verbosity_group = p.add_mutually_exclusive_group()
    verbosity_group.add_argument(
        "--verbose",
        dest="verbose",
        action="store_true",
        default=True,
        help="Print progress information (default).",
    )
    verbosity_group.add_argument(
        "--quiet",
        dest="verbose",
        action="store_false",
        help="Reduce printed output.",
    )

    return p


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
        do_fgmax=args.do_fgmax,
        do_gauges=args.do_gauges,
        transects_path=args.transects_path,
        transects_layer=args.transects_layer,
        transect_ids=args.transect_ids,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()