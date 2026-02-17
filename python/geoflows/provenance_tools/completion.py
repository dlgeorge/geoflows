from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Tuple


def _first_int(s: str) -> Optional[int]:
    m = re.search(r"[-+]?\d+", s)
    return int(m.group()) if m else None


def _first_float(s: str) -> Optional[float]:
    m = re.search(r"[-+]?(?:\d+\.?\d*|\d*\.?\d+)(?:[eE][-+]?\d+)?", s)
    return float(m.group()) if m else None


def parse_claw_data(path: str = "claw.data") -> Tuple[Optional[int], Optional[float]]:
    nout = None
    tfinal = None
    p = Path(path)
    if not p.is_file():
        return None, None

    with p.open() as f:
        for line in f:
            s = line.split("#", 1)[0].strip().lower()
            if not s:
                continue
            if "tfinal" in s and tfinal is None:
                tfinal = _first_float(s)
            elif ("nout" in s or "num_output_times" in s) and nout is None:
                nout = _first_int(s)

    return nout, tfinal


def read_time_from_fort_t(path: Path) -> Optional[float]:
    try:
        text = Path(path).read_text()
    except Exception:
        return None
    return _first_float(text)


def check_simulation_complete(
    output_dir: str = "_output",
    claw_data_path: str = "claw.data",
    rel_tol: float = 1e-6,
) -> Tuple[bool, str]:
    outdir = Path(output_dir)
    if not outdir.is_dir():
        return False, f"Output directory {output_dir} not found"

    nout, tfinal = parse_claw_data(claw_data_path)
    if nout is None or tfinal is None:
        return False, "Could not parse nout and/or tfinal from claw.data"

    fort_ts = []
    for p in outdir.glob("fort.t*"):
        m = re.search(r"(\d{3,})$", p.name)  # fort.t0001 or fort.tck01717
        if m:
            fort_ts.append((int(m.group(1)), p))

    if not fort_ts:
        return False, "No fort.t* files found in output directory"

    max_idx, last_path = max(fort_ts, key=lambda x: x[0])

    if max_idx < nout:
        return False, f"Last fort.t index {max_idx} < expected nout {nout}"

    t_last = read_time_from_fort_t(last_path)
    if t_last is None:
        return False, f"Could not read time from {last_path.name}"

    scale = max(1.0, abs(tfinal))
    if abs(t_last - tfinal) > rel_tol * scale:
        return False, f"Last fort.t time {t_last} != tfinal {tfinal}"

    return True, f"Found {last_path.name} (index {max_idx}) with time {t_last} matching tfinal {tfinal}"
