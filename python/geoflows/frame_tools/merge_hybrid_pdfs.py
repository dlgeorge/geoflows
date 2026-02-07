from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
import re

FRAME_RE = re.compile(r"^(frame\d{5})_bg\.pdf$")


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

    Args:
        frames_dir: Directory containing the frame PDFs.
        keep_parts: If False, delete *_bg.pdf and *_txt.pdf after successful merge.
        force: If True, overwrite existing out.pdf even if up-to-date.
        strict: If True, raise if a bg exists without its txt overlay.
        verbose: Print actions.
        dry_run: Don't run qpdf / delete; just report.

    Returns:
        Number of merged outputs produced.
    """
    frames_dir = Path(frames_dir)

    qpdf = shutil.which("qpdf")
    if not qpdf:
        raise RuntimeError("qpdf not found on PATH. Install with: sudo apt install qpdf")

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
