from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

FRAME_RE = re.compile(r"^(frame\d{5})_bg\.pdf$")

_PDFINFO_RE = re.compile(r"Page size:\s*([\d.]+)\s*x\s*([\d.]+)\s*pts", re.IGNORECASE)


def _page_size_pts(pdf: Path) -> tuple[float, float] | None:
    """Return (w_pts, h_pts) from pdfinfo, or None if pdfinfo not available / parse fails."""
    pdfinfo = shutil.which("pdfinfo")
    if not pdfinfo:
        return None
    try:
        out = subprocess.run([pdfinfo, str(pdf)], check=True, capture_output=True, text=True).stdout
    except Exception:
        return None
    m = _PDFINFO_RE.search(out)
    if not m:
        return None
    return float(m.group(1)), float(m.group(2))


def merge_hybrid_pdfs(
    frames_dir: str | Path,
    keep_parts: bool = True,
    *,
    force: bool = False,
    strict: bool = False,
    verbose: bool = True,
    dry_run: bool = False,
) -> int:
    """
    Merge PlotType15 hybrid PDFs:
      frame00000_bg.pdf  (raster background)
      frame00000_txt.pdf (vector text overlay)
    -> frame00000.pdf

    Uses: qpdf --overlay txt -- bg out

    Notes:
      - Assumes bg/txt were exported in a consistent coordinate system (recommended: MATLAB
        exportgraphics(..., Padding="figure") for BOTH bg and txt).
      - If pdfinfo is available, warns if page sizes differ (common cause of misalignment).
    """
    frames_dir = Path(frames_dir)

    qpdf = shutil.which("qpdf")
    if not qpdf:
        raise RuntimeError("qpdf not found on PATH. Install with: conda-forge qpdf or system qpdf")

    n = 0
    for bg in sorted(frames_dir.glob("frame?????_bg.pdf")):
        m = FRAME_RE.match(bg.name)
        if not m:
            continue

        base = m.group(1)
        txt = frames_dir / f"{base}_txt.pdf"
        out = frames_dir / f"{base}.pdf"

        if not txt.exists():
            msg = f"Missing overlay: {txt.name} (background exists: {bg.name})"
            if strict:
                raise FileNotFoundError(msg)
            if verbose:
                print(f"[skip] {msg}")
            continue

        if out.exists() and not force:
            out_mtime = out.stat().st_mtime
            if out_mtime >= bg.stat().st_mtime and out_mtime >= txt.stat().st_mtime:
                if verbose:
                    print(f"[skip] {out.name} up-to-date")
                continue

        # Optional sanity check: warn if page sizes differ
        if verbose:
            bg_sz = _page_size_pts(bg)
            txt_sz = _page_size_pts(txt)
            if bg_sz and txt_sz and bg_sz != txt_sz:
                print(f"[warn] page size mismatch: {bg.name}={bg_sz} pts, {txt.name}={txt_sz} pts")

        cmd = [qpdf, "--overlay", str(txt), "--", str(bg), str(out)]
        if verbose:
            print(("[dry] " if dry_run else "") + " ".join(cmd))

        if not dry_run:
            subprocess.run(cmd, check=True)
            if not keep_parts:
                bg.unlink(missing_ok=True)
                txt.unlink(missing_ok=True)

        n += 1

    if verbose:
        print(f"merged {n} frame(s)")
    return n
