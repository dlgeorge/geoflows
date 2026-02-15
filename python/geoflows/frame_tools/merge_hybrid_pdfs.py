from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Tuple

FRAME_RE = re.compile(r"^(frame\d{5})_bg\.pdf$")

# PDF content stream affine transform matcher: "a b c d e f cm"
_CM_RE = re.compile(
    rb"(?P<a>-?\d+(?:\.\d+)?)\s+"
    rb"(?P<b>-?\d+(?:\.\d+)?)\s+"
    rb"(?P<c>-?\d+(?:\.\d+)?)\s+"
    rb"(?P<d>-?\d+(?:\.\d+)?)\s+"
    rb"(?P<e>-?\d+(?:\.\d+)?)\s+"
    rb"(?P<f>-?\d+(?:\.\d+)?)\s+cm\b"
)


def _mat_mul(A: Tuple[float, float, float, float, float, float],
             B: Tuple[float, float, float, float, float, float]
             ) -> Tuple[float, float, float, float, float, float]:
    """Multiply two PDF 'cm' affine matrices."""
    a1, b1, c1, d1, e1, f1 = A
    a2, b2, c2, d2, e2, f2 = B
    return (
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    )


def _mat_inv(T: Tuple[float, float, float, float, float, float]
             ) -> Tuple[float, float, float, float, float, float]:
    """Inverse of a PDF 'cm' affine matrix."""
    a, b, c, d, e, f = T
    det = a * d - b * c
    if det == 0:
        raise ValueError("singular cm matrix (det=0)")
    inv_det = 1.0 / det
    ai = d * inv_det
    bi = -b * inv_det
    ci = -c * inv_det
    di = a * inv_det
    ei = -(e * ai + f * ci)
    fi = -(e * bi + f * di)
    return (ai, bi, ci, di, ei, fi)


def _find_cms(data: bytes, n: int = 2) -> list[Tuple[float, float, float, float, float, float]]:
    """Find up to n 'cm' matrices in a bytes blob (usually a stream head)."""
    out: list[Tuple[float, float, float, float, float, float]] = []
    for m in _CM_RE.finditer(data):
        out.append(tuple(float(m.group(k)) for k in (b"a", b"b", b"c", b"d", b"e", b"f")))
        if len(out) >= n:
            break
    return out


def _approx_equal(A: Tuple[float, float, float, float, float, float],
                  B: Tuple[float, float, float, float, float, float],
                  tol: float = 1e-6) -> bool:
    return all(abs(a - b) <= tol for a, b in zip(A, B))


def _normalize_overlay_to_bg(
    bg_pdf: Path,
    txt_pdf: Path,
    out_pdf: Path,
    *,
    verbose: bool = False,
) -> bool:
    """
    Create out_pdf from txt_pdf such that its page boxes and initial coordinate transform
    match bg_pdf, so qpdf --overlay lands correctly.

    Returns True if a transform correction was applied, False if not needed/possible.

    Requires: pikepdf
    """
    import pikepdf

    with pikepdf.open(bg_pdf) as bg, pikepdf.open(txt_pdf) as txt:
        bpage = bg.pages[0]
        tpage = txt.pages[0]

        # 1) Copy page boxes (MediaBox/CropBox/etc.) from bg -> txt (foreign object safe)
        for box in ("/MediaBox", "/CropBox", "/BleedBox", "/TrimBox", "/ArtBox"):
            if box in bpage:
                tpage[box] = txt.copy_foreign(bpage[box])

        # 2) If Rotate exists, copy it too (rare, but easy)
        if "/Rotate" in bpage:
            tpage["/Rotate"] = bpage["/Rotate"]

        # 3) Read first content stream heads and infer initial transforms.
        bcont = bpage.get("/Contents", None)
        tcont = tpage.get("/Contents", None)
        if bcont is None or tcont is None:
            txt.save(out_pdf)
            return False

        bstreams = bcont if isinstance(bcont, pikepdf.Array) else pikepdf.Array([bcont])
        tstreams = tcont if isinstance(tcont, pikepdf.Array) else pikepdf.Array([tcont])
        if len(bstreams) == 0 or len(tstreams) == 0:
            txt.save(out_pdf)
            return False

        b0 = bstreams[0].read_bytes()
        t0 = tstreams[0].read_bytes()

        # Parse first cm from bg; first two cm from txt (MATLAB often uses 2: page map + translate)
        bg_cms = _find_cms(b0[:8192], n=1)
        txt_cms = _find_cms(t0[:16384], n=2)

        if not bg_cms or not txt_cms:
            txt.save(out_pdf)
            return False

        T_bg = bg_cms[0]
        T_txt = txt_cms[0]
        if len(txt_cms) >= 2:
            T_txt = _mat_mul(txt_cms[1], T_txt)

        if _approx_equal(T_bg, T_txt, tol=1e-6):
            # Boxes may have been copied, but no transform correction needed.
            txt.save(out_pdf)
            return False

        # 4) Prepend correction M = T_bg * inv(T_txt)
        M = _mat_mul(T_bg, _mat_inv(T_txt))

        if verbose:
            print(f"[xfm] bg cm:  {T_bg}")
            print(f"[xfm] txt cm: {T_txt}")
            print(f"[xfm] M:      {M}")

        prefix = (
            f"q {M[0]:.9f} {M[1]:.9f} {M[2]:.9f} {M[3]:.9f} {M[4]:.9f} {M[5]:.9f} cm\n"
        ).encode("ascii")
        suffix = b"\nQ\n"

        tstreams[0].write(prefix + t0 + suffix)

        txt.save(out_pdf)
        return True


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

    Enhancement:
      If pikepdf is available, normalize overlay page boxes AND initial coordinate transform
      to match background before overlaying. This fixes MATLAB exports where _txt and _bg
      are anchored/cropped differently (different cm transforms).
    """
    frames_dir = Path(frames_dir)

    qpdf = shutil.which("qpdf")
    if not qpdf:
        raise RuntimeError("qpdf not found on PATH. Install with: conda-forge qpdf or system qpdf")

    # Detect pikepdf availability once (optional dependency).
    have_pikepdf = True
    try:
        import pikepdf  # noqa: F401
    except Exception:
        have_pikepdf = False
        if verbose:
            print("[info] pikepdf not available; overlay normalization disabled (alignment may be off)")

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

        txt_for_overlay: Path = txt
        tmp_norm: Optional[Path] = None

        if have_pikepdf:
            tmp_norm = frames_dir / f"{base}_txt_norm.pdf"
            try:
                if verbose:
                    print(f"[norm] {txt.name} -> {tmp_norm.name} (match {bg.name})")
                if not dry_run:
                    applied = _normalize_overlay_to_bg(bg, txt, tmp_norm, verbose=False)
                else:
                    applied = False
                txt_for_overlay = tmp_norm
                if verbose and not dry_run:
                    print(f"[norm] transform applied: {applied}")
            except Exception as e:
                txt_for_overlay = txt
                if verbose:
                    print(f"[warn] normalize failed for {txt.name}: {e} (overlaying raw txt)")

        cmd = [qpdf, "--overlay", str(txt_for_overlay), "--", str(bg), str(out)]
        if verbose:
            print(("[dry] " if dry_run else "") + " ".join(cmd))

        if not dry_run:
            subprocess.run(cmd, check=True)

            # cleanup temp normalized file
            if tmp_norm is not None:
                tmp_norm.unlink(missing_ok=True)

            if not keep_parts:
                bg.unlink(missing_ok=True)
                txt.unlink(missing_ok=True)

        n += 1

    if verbose:
        print(f"merged {n} frame(s)")
    return n
