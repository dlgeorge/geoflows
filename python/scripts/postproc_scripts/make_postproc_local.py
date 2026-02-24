from __future__ import annotations
"""
make_postproc_local.py  (geometry-only, local driver)

Drop this next to setrun.py and run:

    python make_postproc_local.py

Edit the "User-editable settings" section below if desired.

Behavior:
- Picks latest _output_<runId>_COMPLETE by mtime (preferred), else latest _output_*_FAILED,
  else falls back to ./_output if present.
- Derives runid from output dir name if it matches _output_<runId>_COMPLETE/_FAILED.
  Otherwise runid = temp_<UTC timestamp>.
- Writes outputs to:
    postproc/geometry/<runid>/
  including:
    run_geometry.gpkg
    per-layer csv/geojson/json (depending on formats below)

Later we can extend this same driver to:
    postproc/fgmax/<runid>/
    postproc/fgout/<runid>/
    postproc/gauges/<runid>/
etc.
"""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Set


# --------------------------------------------------------------------------------------
# User-editable settings
# --------------------------------------------------------------------------------------

# If None: auto-detect latest output directory (recommended)
OUTPUT_DIR: Optional[str] = None  # e.g. "_output_2026-02-19_UTC-1735_COMPLETE" or "_output"

# If None: derive from OUTPUT_DIR name; if not parseable -> temp_<UTC timestamp>
RUN_ID: Optional[str] = None  # e.g. "2026-02-19_UTC-1735"

# prepend to name of output, e.g., "runID-2026-02-19_UTC-1735"
RUN_DIR_PREFIX = "runID-"

# Optional CRS override; None means "let geoflows.gis_tools decide/infer"
CRS: Optional[str] = "EPSG:3740"  # e.g. "EPSG:32610"

# Outputs to emit. Always writes gpkg as primary.
FORMATS: Set[str] = {"gpkg", "csv", "geojson", "json"}

# Output base directory (relative to the simulation dir)
POSTPROC_BASE = Path("postproc")

# Name of gpkg inside postproc/geometry/<runid>/
GPKG_NAME = "run_geometry.gpkg"

VERBOSE = True


# --------------------------------------------------------------------------------------
# Internals
# --------------------------------------------------------------------------------------

RUN_DIR_RE = re.compile(r"^_output_(?P<runid>.+)_(?P<status>COMPLETE|FAILED)$")


def _utc_now_runid_temp() -> str:
    return datetime.now(timezone.utc).strftime("temp_%Y-%m-%d_UTC-%H%M")


def _extract_runid_from_output_dirname(name: str) -> Optional[str]:
    m = RUN_DIR_RE.match(name)
    return m.group("runid") if m else None


def _find_latest_output_dir(cwd: Path, prefer_complete: bool = True) -> Optional[Path]:
    """
    Find latest output directory under cwd.
    Prefers COMPLETE if prefer_complete=True.
    """
    candidates = []
    for p in cwd.glob("_output_*"):
        if not p.is_dir():
            continue
        if not RUN_DIR_RE.match(p.name):
            continue
        candidates.append(p)

    if not candidates:
        p = cwd / "_output"
        return p if p.is_dir() else None

    if prefer_complete:
        completes = [p for p in candidates if p.name.endswith("_COMPLETE")]
        if completes:
            return max(completes, key=lambda x: x.stat().st_mtime)

    return max(candidates, key=lambda x: x.stat().st_mtime)


@dataclass
class Paths:
    sim_dir: Path
    output_dir: Path
    runid: str
    geom_dir: Path
    gpkg_path: Path


def _resolve_paths(
    *,
    sim_dir: Path,
    output_dir_setting: Optional[str],
    runid_setting: Optional[str],
    postproc_base: Path,
    gpkg_name: str,
) -> Paths:
    sim_dir = Path(sim_dir).resolve()

    # output dir
    if output_dir_setting:
        output_dir = (sim_dir / output_dir_setting).resolve()
    else:
        output_dir = _find_latest_output_dir(sim_dir, prefer_complete=True)
        if output_dir is None:
            raise FileNotFoundError(
                "Could not find an _output_<runId>_(COMPLETE|FAILED) directory (or _output). "
                "Set OUTPUT_DIR at top of this file."
            )

    # runid
    if runid_setting:
        runid = runid_setting
    else:
        rid = _extract_runid_from_output_dirname(output_dir.name)
        runid = rid if rid else _utc_now_runid_temp()

    # geometry output dir
    geom_dir = (sim_dir / postproc_base / "geometry" / f"{RUN_DIR_PREFIX}{runid}").resolve()
    geom_dir.mkdir(parents=True, exist_ok=True)

    gpkg_path = geom_dir / gpkg_name

    return Paths(sim_dir=sim_dir, output_dir=output_dir, runid=runid, geom_dir=geom_dir, gpkg_path=gpkg_path)


def _normalize_formats(fmts: Set[str]) -> Set[str]:
    out = {f.strip().lower() for f in fmts if f and f.strip()}
    out.add("gpkg")  # always
    return out


def main() -> None:
    sim_dir = Path.cwd()
    fmts = _normalize_formats(FORMATS)

    paths = _resolve_paths(
        sim_dir=sim_dir,
        output_dir_setting=OUTPUT_DIR,
        runid_setting=RUN_ID,
        postproc_base=POSTPROC_BASE,
        gpkg_name=GPKG_NAME,
    )

    if VERBOSE:
        print("[postproc_local] geometry-only")
        print(f"[postproc_local] sim_dir   : {paths.sim_dir}")
        print(f"[postproc_local] output_dir: {paths.output_dir}")
        print(f"[postproc_local] runid     : {paths.runid}")
        print(f"[postproc_local] geom_dir  : {paths.geom_dir}")
        print(f"[postproc_local] gpkg      : {paths.gpkg_path}")
        print(f"[postproc_local] formats   : {sorted(fmts)}")

    # ---- call into geoflows.gis_tools ----
    from geoflows.gis_tools.run_geometry import run_geometry

    run_geometry(
        run_dir=paths.output_dir,
        out_dir=paths.geom_dir,
        run_id=paths.runid,
        gpkg_name=GPKG_NAME,
        formats=fmts,
        crs=CRS,          # None is OK: let gis_tools infer/default
        verbose=VERBOSE,
    )

        # ---- fgmax ----
    from geoflows.gis_tools.run_fgmax import run_fgmax

    fgmax_dir = (paths.sim_dir / POSTPROC_BASE / "fgmax" / f"{RUN_DIR_PREFIX}{paths.runid}").resolve()
    fgmax_dir.mkdir(parents=True, exist_ok=True)

    run_fgmax(
        run_dir=paths.output_dir,
        out_dir=fgmax_dir,
        run_id=paths.runid,
        crs=CRS,               # None ok
        compress="zstd",        # or "deflate" if you want legacy
        zstd_level=9,
        blocksize=256,
        arrival_nodata=-9999.0,
        verbose=VERBOSE,
    )

    # receipt
    receipt = {
        "runid": paths.runid,
        "output_dir": str(paths.output_dir),
        "postproc_geometry_dir": str(paths.geom_dir),
        "gpkg": str(paths.gpkg_path),
        "formats": sorted(fmts),
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    receipt_path = paths.geom_dir / "postproc_geometry_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")

    if VERBOSE:
        print(f"[postproc_local] wrote receipt: {receipt_path}")


if __name__ == "__main__":
    main()
