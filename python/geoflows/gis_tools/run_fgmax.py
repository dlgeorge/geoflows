# geoflows/gis_tools/run_fgmax.py
"""
geoflows.gis_tools.run_fgmax

Runner/orchestrator for fgmax post-processing.

Matches the pattern of geoflows.gis_tools.run_geometry.run_geometry:
- library runner takes a run_dir (your output directory)
- writes outputs into an explicit out_dir (created by the local driver)
- uses run_id (without prefix) for metadata/provenance tagging
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Set, Union

from .fgmax import make_all_fgmax_geotiffs


def run_fgmax(
    *,
    run_dir: Union[str, Path],
    out_dir: Union[str, Path],
    run_id: str,
    crs: Optional[str] = None,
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
) -> None:
    """
    Create multi-band fgmax GeoTIFFs from fgmax outputs in run_dir.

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

    make_all_fgmax_geotiffs(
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

    if verbose:
        print(f"[run_fgmax] done (run_id={run_id}) -> {out_dir}")