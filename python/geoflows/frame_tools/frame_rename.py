"""
geoflows.frame_tools.frame_rename

Copy a sequence of frame image files into a subdirectory, renaming them so the
numeric portion represents *physical time expressed in the output units* (sec/min/hr),
not the original frame index.

Typical input pattern:
    <in_basename><digits><ext>
Example:
    frame00001.png, frame00002.png, ...

Time mapping:
    t_seconds = index * dt * (input_unit -> seconds)
    t_out     = t_seconds / (output_unit -> seconds)

Output naming:
    <out_basename><t_out_int_padded>_<output_unit><ext>

Subsampling (out_interval)
--------------------------
If out_interval is provided (in output-unit ticks), only keep frames whose
output-time index is a multiple of out_interval.

Example:
    dt=60 sec, output_unit="min", out_interval=10 keeps:
        t_out = 0, 10, 20, 30, ... minutes
This is based on physical time computed from the parsed index, so it behaves
correctly even if some input indices are missing on disk.

Behavior
--------
- Copies files (does not modify originals)
- Determines numeric padding width from the widest numeric run in matching input names
- Warns if t_out is not an integer within tolerance
- If out_interval is set, non-integer t_out frames are skipped (with warning)
- Warns and skips if output name would collide/overwrite
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import shutil
import sys


PathLike = Union[str, Path]

UNIT_TO_SECONDS: Dict[str, float] = {"sec": 1.0, "min": 60.0, "hr": 3600.0}


@dataclass(frozen=True)
class RenameIndex2TimeResult:
    input_dir: Path
    output_dir: Path
    matched_files: int
    copied_files: int
    skipped_collisions: int
    skipped_by_interval: int
    non_integer_times: int
    pad_width: int
    dt_seconds: float
    input_unit: str
    output_unit: str
    in_basename: str
    out_basename: str
    ext: str
    out_interval: Optional[int]
    tol: float
    dry_run: bool


def rename_frameindex2time(
    *,
    dt: float,
    input_unit: str = "sec",
    output_unit: str = "min",
    in_basename: str = "frame",
    out_basename: Optional[str] = None,
    ext: str = ".png",
    input_dir: PathLike = ".",
    out_dir: Optional[PathLike] = None,
    out_interval: Optional[int] = None,
    tol: float = 1e-9,
    dry_run: bool = False,
    verbose: bool = True,
) -> RenameIndex2TimeResult:
    """
    Copy <in_basename><digits><ext> files into a subfolder, renaming so <digits>
    represents physical time in output units.

    Parameters
    ----------
    dt : float
        Time between successive frames (in input_unit).
    input_unit : {"sec","min","hr"}
        Units for dt. Default "sec".
    output_unit : {"sec","min","hr"}
        Units to express physical time in output filenames. Default "min".
    in_basename : str
        Input basename prefix. Default "frame".
    out_basename : Optional[str]
        Output basename prefix. Default: same as in_basename.
    ext : str
        Extension to process (input and output). Default ".png".
    input_dir : PathLike
        Directory containing input files. Default current directory.
    out_dir : Optional[PathLike]
        Output directory (relative to input_dir if relative). Default: named_by_<output_unit>
        under input_dir.
    out_interval : Optional[int]
        If provided, only keep frames where the output-time index (in output_unit ticks)
        is a multiple of out_interval. Example: output_unit="min", out_interval=10 keeps
        0,10,20,... minutes.
    tol : float
        Tolerance for treating t_out as integer. Default 1e-9.
    dry_run : bool
        If True, do not copy; just report what would happen. Default False.
    verbose : bool
        Print progress and warnings. Default True.

    Returns
    -------
    RenameIndex2TimeResult
    """
    input_dir = Path(input_dir).resolve()
    ext = _normalize_ext(ext)

    if input_unit not in UNIT_TO_SECONDS:
        raise ValueError("input_unit must be one of: sec, min, hr")
    if output_unit not in UNIT_TO_SECONDS:
        raise ValueError("output_unit must be one of: sec, min, hr")
    if out_interval is not None and out_interval <= 0:
        raise ValueError("out_interval must be a positive integer (or None)")

    out_basename2 = out_basename if out_basename is not None else in_basename
    #out_dir_name = Path(out_dir) if out_dir is not None else Path(f"named_by_{output_unit}")
    #output_dir = (input_dir / out_dir_name).resolve()

    if out_dir is None:
        output_dir = Path(f"named_by_{output_unit}").resolve()
    else:
        out_path = Path(out_dir)
        if out_path.is_absolute():
            output_dir = out_path.resolve()
        else:
            # Interpret relative to current working directory (driver location)
            output_dir = (Path.cwd() / out_path).resolve()


    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    dt_seconds = dt * UNIT_TO_SECONDS[input_unit]
    out_scale = UNIT_TO_SECONDS[output_unit]

    pattern = f"{in_basename}*{ext}"
    files = sorted(input_dir.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No files matching '{pattern}' in {input_dir}")

    parsed: List[Tuple[Path, int]] = []
    widths: List[int] = []

    for src in files:
        stem = src.stem
        if not stem.startswith(in_basename):
            continue
        idx_str = stem[len(in_basename):]
        if not idx_str.isdigit():
            continue
        parsed.append((src, int(idx_str)))
        widths.append(len(idx_str))

    if not parsed:
        raise FileNotFoundError(f"No files matching '{in_basename}<digits>{ext}' in {input_dir}")

    pad_width = max(widths)

    copied = 0
    collisions = 0
    skipped_interval = 0
    nonints = 0

    # prevent duplicates within this run too
    planned: set[Path] = set()

    for src, idx in parsed:
        t_seconds = idx * dt_seconds
        t_out = t_seconds / out_scale

        is_int = _is_integer(t_out, tol=tol)
        if not is_int:
            nonints += 1
            if verbose:
                print(
                    f"WARNING: {src.name}: {t_seconds:.6f} s = {t_out:.6f} {output_unit} (not integer)",
                    file=sys.stderr,
                )
            # If selecting a regular output-time schedule, ambiguous non-integer times are skipped
            if out_interval is not None:
                skipped_interval += 1
                continue

        out_idx = int(round(t_out))

        # Interval filter in output units (time-based, not "every Nth file")
        if out_interval is not None and (out_idx % out_interval) != 0:
            skipped_interval += 1
            continue

        out_idx_str = f"{out_idx:0{pad_width}d}"
        dst_name = f"{out_basename2}{out_idx_str}_{output_unit}{ext}"
        dst = output_dir / dst_name

        if dst.exists() or dst in planned:
            collisions += 1
            if verbose:
                print(
                    f"WARNING: collision/exists, would overwrite: {dst_name} (from {src.name}) — skipping",
                    file=sys.stderr,
                )
            continue

        planned.add(dst)

        if not dry_run:
            shutil.copy2(src, dst)
        copied += 1

    if verbose:
        action = "Would copy" if dry_run else "Copied"
        print(f"\n{action} {copied} files → {output_dir}")
        if out_interval is not None:
            print(f"Kept only times where (time_in_{output_unit}) % {out_interval} == 0")
        if nonints:
            print("WARNING: Some files did not align with integer output times.", file=sys.stderr)
        if collisions:
            print("WARNING: Some outputs collided (same time index) and were skipped.", file=sys.stderr)

    return RenameIndex2TimeResult(
        input_dir=input_dir,
        output_dir=output_dir,
        matched_files=len(parsed),
        copied_files=copied,
        skipped_collisions=collisions,
        skipped_by_interval=skipped_interval,
        non_integer_times=nonints,
        pad_width=pad_width,
        dt_seconds=dt_seconds,
        input_unit=input_unit,
        output_unit=output_unit,
        in_basename=in_basename,
        out_basename=out_basename2,
        ext=ext,
        out_interval=out_interval,
        tol=tol,
        dry_run=dry_run,
    )


def _normalize_ext(ext: str) -> str:
    ext = ext.strip()
    if not ext:
        raise ValueError("ext must be non-empty (e.g., '.png')")
    return ext if ext.startswith(".") else f".{ext}"


def _is_integer(x: float, tol: float) -> bool:
    return abs(x - round(x)) < tol
