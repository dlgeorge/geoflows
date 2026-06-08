# geoflows/gis_tools/run_fgmax.py
"""
geoflows.gis_tools.run_fgmax

High-level runner for fgmax post-processing.

This function creates multi-band fgmax GeoTIFFs from a D-Claw/GeoClaw run
directory, and optionally exports selected bands as single-band GeoTIFFs.

It follows the same pattern as run_geometry:
    - takes a run_dir (input)
    - writes to an explicit out_dir (output)
    - uses run_id for logging/provenance


BASIC USAGE
-----------

from geoflows.gis_tools.run_fgmax import run_fgmax

run_fgmax(
    run_dir="_output_2026-03-13_UTC-2037_COMPLETE",
    out_dir="postproc/runID-2026-03-13_UTC-2037/fgmax",
    run_id="2026-03-13_UTC-2037",
)


COMMON PATTERN (USED BY make_postproc.py)
----------------------------------------

run_fgmax(
    run_dir=run_dir,
    out_dir=fgmax_dir,
    run_id=run_id,
    crs="EPSG:26910",
    split_bands=False,
    export_named_bands={
        "arrival time": arrival_dir,
        "max(h)": maxdepth_dir,
    },
)


WHAT IT DOES
------------

1. Reads fgmax_grids.data to determine fgmax grids
2. Reads fgmaxXXXX.txt files from run_dir
3. Writes multi-band GeoTIFFs to out_dir:
       fgmax0000_<date>.tif
       fgmax0001_<date>.tif
       ...

4. Optionally:
   - split all bands into per-band GeoTIFFs
   - export selected named bands to user-defined directories


BAND NAMES (num_fgmax_val = 5)
-----------------------------

Key bands commonly used:

    "max(h)"        → maximum flow depth
    "arrival time"  → inundation arrival time
    "max(eta)"      → derived (max(h) + b)

Band selection uses the exact band description strings.


OUTPUT OPTIONS
--------------

split_bands=True
    Export ALL bands into directories like:
        out_dir/fgmax0000/
        out_dir/fgmax0001/

export_named_bands={...}
    Export only selected bands to specified directories:

    {
        "arrival time": Path(".../arrivaltimes"),
        "max(h)": Path(".../maxdepths"),
    }

    Output filenames:
        fgmax0000_arrival_time.tif
        fgmax0000_maxh.tif


NOTES
-----

- run_id is used only for logging (not required for file naming)
- CRS defaults to EPSG:4326 if not provided
- Compression defaults to ZSTD (level 9) with tiling and predictor
- Missing fgmaxXXXX.txt files are skipped with a warning
- Wetness masking is applied by default (max(h) > 0)
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Optional, Union

import rasterio

from .fgmax import (
    _sanitize_for_filename,
    export_all_bands_to_single_tifs,
    extract_single_band,
    make_all_fgmax_geotiffs,
)


def run_fgmax(
    *,
    run_dir: Union[str, Path],
    out_dir: Union[str, Path],
    run_id: str,
    crs: Optional[str] = None,
    # multiband GeoTIFF creation options
    compress: str = "zstd",
    zstd_level: int = 9,
    blocksize: int = 256,
    arrival_nodata: float = -9999.0,
    json_metadata_path: Optional[Union[str, Path]] = None,
    rundate: Optional[str] = None,
    mask_by_wetness: bool = True,
    mask_time_bands: bool = True,
    mask_min_h: bool = False,
    verbose: bool = True,
    # optional full split
    split_bands: bool = True,
    split_dir_by_fgno: bool = True,
    include_band_index: bool = True,
    # NEW: export only selected named bands to explicit directories
    selected_band_names: Optional[list[str]] = None,
    export_named_bands: Optional[Mapping[str, Union[str, Path]]] = None,
) -> None:
    """
    Create multi-band fgmax GeoTIFFs from fgmax outputs in run_dir.

    Optional postprocessing:
      1. split all bands to per-band GeoTIFFs
      2. export selected named bands directly to explicit directories

    Parameters
    ----------
    run_dir:
        Directory containing fgmax_grids.data and fgmax####.txt files
        (typically your _output_*_COMPLETE directory).
    out_dir:
        Destination directory for multiband fgmax GeoTIFFs.
    run_id:
        Run identifier (without prefix). Used only for logging/provenance by callers.
    crs:
        CRS string like "EPSG:3740". If None, defaults to EPSG:4326 inside fgmax writer.
    split_bands:
        If True, split each multiband fgmax GeoTIFF into all individual single-band GeoTIFFs.
    split_dir_by_fgno:
        If True, place per-band outputs under out_dir/<fgmax####>/.
        If False, place under out_dir/<tif_stem>/ (includes rundate).
    include_band_index:
        If True, include bXX in output filenames when splitting all bands.
    export_named_bands:
        Optional mapping like:
            {
                "arrival time": Path(".../arrivaltimes"),
                "max(h)": Path(".../maxdepths"),
            }
        Uses exact band descriptions from the multiband GeoTIFFs.
    """
    run_dir = Path(run_dir).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    output_crs = crs if crs else "EPSG:4326"

    grids_file = run_dir / "fgmax_grids.data"
    if not grids_file.exists():
        raise FileNotFoundError(f"fgmax_grids.data not found in run_dir: {run_dir}")

    written = make_all_fgmax_geotiffs(
        data_dir=run_dir,
        out_dir=out_dir,
        arrival_nodata=arrival_nodata,
        output_crs=output_crs,
        compress=compress,
        json_metadata_path=json_metadata_path,
        rundate=rundate,
        mask_by_wetness=mask_by_wetness,
        mask_time_bands=mask_time_bands,
        mask_min_h=mask_min_h,
        blocksize=blocksize,
        zstd_level=zstd_level,
        selected_band_names=selected_band_names,
        verbose=verbose,
    )

    if split_bands:
        for tif_path in written:
            stem = tif_path.stem  # e.g. fgmax0000_2025-09-12
            fgno_dirname = stem.split("_", 1)[0] if split_dir_by_fgno else stem
            bands_out_dir = out_dir / fgno_dirname

            export_all_bands_to_single_tifs(
                tif_path,
                out_dir=bands_out_dir,
                prefix=stem,
                include_band_index=include_band_index,
                force_best_compression=True,
                compress=None,
                zstd_level=zstd_level,
                blocksize=blocksize,
                verbose=verbose,
            )

    if export_named_bands and selected_band_names is None:
        for tif_path in written:
            fgno_stem = tif_path.stem.split("_", 1)[0]  # fgmax0000

            with rasterio.open(tif_path) as src:
                descriptions = list(src.descriptions or [])

            for band_name, dest_dir in export_named_bands.items():
                if band_name not in descriptions:
                    if verbose:
                        print(f"[run_fgmax] warning: band {band_name!r} not found in {tif_path.name}")
                    continue

                band_index = descriptions.index(band_name) + 1
                slug = _sanitize_for_filename(band_name, default=f"band{band_index:02d}")

                dest_dir = Path(dest_dir).resolve()
                dest_dir.mkdir(parents=True, exist_ok=True)

                out_name = f"{fgno_stem}_{slug}.tif"
                out_path = dest_dir / out_name

                extract_single_band(
                    tif_path,
                    out_path,
                    band_index=band_index,
                    force_best_compression=True,
                    compress=None,
                    zstd_level=zstd_level,
                    blocksize=blocksize,
                )

                if verbose:
                    print(
                        f"[run_fgmax] exported band {band_index} ({band_name!r}) "
                        f"-> {out_path}"
                    )

    if verbose:
        print(f"[run_fgmax] done (run_id={run_id}) -> {out_dir}")