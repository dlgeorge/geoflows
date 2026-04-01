"""
geoflows.gis_tools.run_gauges

High-level runner for computing transect discharge products
from D-Claw / GeoClaw gauge output.

Pattern matches run_fgmax and run_geometry:
    - takes run_dir
    - writes to out_dir
    - uses run_id for logging

BASIC USAGE
-----------

from geoflows.gis_tools.run_gauges import run_gauges

run_gauges(
    run_dir="_output_2026-03-13_UTC-2037_COMPLETE",
    out_dir="postproc/runID-2026-03-13_UTC-2037/gauges/discharge",
    run_id="2026-03-13_UTC-2037",
    transect_ids=[42, 43],
    transects_path="gis/transects.gpkg",
    layer="transects",
)

NOTES
-----

- Expects raw gauge files like gauge42000.txt, gauge42001.txt, ...
- Assumes transect gauge numbering:
      gaugeno = transect_id * 1000 + point_index
- Reads transect geometry from GeoJSON or GPKG
- Writes one discharge product file per transect
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from geoflows.gauge_tools.discharge import write_transect_discharge


def run_gauges(
    *,
    run_dir: str | Path,
    out_dir: str | Path,
    run_id: str,
    transect_ids: Iterable[int],
    transects_path: str | Path,
    layer: str = "transects",
    verbose: bool = True,
) -> None:
    """
    Compute discharge products for one or more transects.
    """
    run_dir = Path(run_dir).resolve()
    out_dir = Path(out_dir).resolve()
    transects_path = Path(transects_path).resolve()

    out_dir.mkdir(parents=True, exist_ok=True)

    if not transects_path.exists():
        raise FileNotFoundError(f"transects_path does not exist: {transects_path}")

    transect_ids = [int(t) for t in transect_ids]
    if not transect_ids:
        raise ValueError("transect_ids must contain at least one transect ID")

    for tid in transect_ids:
        outfile = out_dir / f"transect_{tid:04d}_discharge.txt"

        if verbose:
            print(f"[run_gauges] transect {tid} -> {outfile}")

        write_transect_discharge(
            outdir=run_dir,
            transect_id=tid,
            transects_path=transects_path,
            outfile=outfile,
            layer=layer,
        )

    if verbose:
        print(f"[run_gauges] done (run_id={run_id}) -> {out_dir}")