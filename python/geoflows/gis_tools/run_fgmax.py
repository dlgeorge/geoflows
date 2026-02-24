# geoflows/gis_tools/run_fgmax.py
"""
geoflows.gis_tools.run_fgmax

Runner/orchestrator for fgmax post-processing.

This matches the pattern of geoflows.gis_tools.run_geometry.run_geometry:
- Takes a run_dir (your _output_* directory containing fgmax files)
- Writes outputs into an explicit out_dir (created by the local driver)
- Uses run_id (without prefix) for logging/provenance by callers

Optional behavior:
- After creating each multiband fgmax GeoTIFF, split it into single-band GeoTIFFs
  placed in subdirectories named by fgmax number (e.g., fgmax0000/).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from .fgmax import make_all_fgmax_geotiffs, export_all_bands_to_single_tifs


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
    # NEW: auto-split single-band products
    split_bands: bool = True,
    split_dir_by_fgno: bool = True,
    include_band_index: bool = True,
) -> None:
    """
    Create multi-band fgmax GeoTIFFs from fgmax outputs in run_dir, and optionally
    split them into per-band single-band GeoTIFFs.

    Parameters
    ----------
    run_dir:
        Directory containing fgmax_grids.data and fgmax####.txt files
        (typically your _output_*_COMPLETE directory).
    out_dir:
        Destination directory (e.g. postproc/fgmax/<runID-...>/).
    run_id:
        Run identifier (without prefix). Used only for logging/provenance by callers.
    crs:
        CRS string like "EPSG:3740". If None, defaults to EPSG:4326 inside fgmax writer.
    split_bands:
        If True, split each multiband fgmax GeoTIFF into individual single-band GeoTIFFs.
    split_dir_by_fgno:
        If True, place per-band outputs under out_dir/<fgmax####>/.
        If False, place under out_dir/<tif_stem>/ (includes rundate).
    include_band_index:
        If True, include bXX in output filenames.
    """
    run_dir = Path(run_dir).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # If caller passes None, keep legacy default of EPSG:4326.
    output_crs = crs if crs else "EPSG:4326"

    # Basic validation early (helpful error message)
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
                prefix=stem,  # keeps date in per-band file names
                include_band_index=include_band_index,
                force_best_compression=True,
                compress=None,  # keep best defaults unless you want override
                zstd_level=zstd_level,
                blocksize=blocksize,
                verbose=verbose,
            )

    if verbose:
        print(f"[run_fgmax] done (run_id={run_id}) -> {out_dir}")