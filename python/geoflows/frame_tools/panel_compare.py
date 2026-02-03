"""
geoflows.frame_tools.panel_compare

Create panel-comparison PNGs from two folders of PNG images, AND generate a
LaTeX build folder that will compile them into a PDF.

Public API
----------
- make_panel_comparisons(...)
- PanelComparisonResult

Auto output directories
-----------------------
You may pass out="auto" and/or texdir="auto" to derive a unique output folder
based on left/right directory basenames:

  _cmp_<left>__VS__<right>/
    merged_panels/
    tex/
    PROVENANCE.json   (optional)

By default this is created under the current working directory. You can change
the parent by passing root=<path>.

Layout
------
layout can be:
- "horizontal": side-by-side (matches heights)
- "vertical"  : top/bottom   (matches widths)
- "auto"      : choose horizontal vs vertical based on the first pair's aspect ratio

Provenance
----------
By default, provenance=True writes PROVENANCE.json into the comparison output root.
Optionally, set provenance_dir to write an additional *versioned* copy suitable for
committing in your local script repo, e.g.:

  provenance_dir=Path("_provenance")
  provenance_tag="SIR_vs_2025-12-31"

This will also write:
  _provenance/PROVENANCE__<runid>__sir_vs_2025-12-31.json

The provenance record includes:
- geoflows git commit/branch/dirty (inferred from this file location)
- local repo git commit/branch/dirty (inferred from current working directory)
- python executable + version, hostname, timestamp
- resolved output paths
- parameters used
- list of matched pairs used (filenames + basic stat info, and optional sha256)
"""

from __future__ import annotations

import os
import re
import math
import json
import socket
import subprocess
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, List, Union


PathLike = Union[str, Path]


@dataclass(frozen=True)
class PanelComparisonResult:
    out_dir: Path
    tex_dir: Path
    merged_files: List[Path]
    n_left: int
    n_right: int
    n_pairs: int
    match_mode: str
    layout: str
    pdf_mode: str
    provenance_path: Optional[Path]
    provenance_versioned_path: Optional[Path]


def make_panel_comparisons(
    *,
    left: PathLike,
    right: PathLike,
    out: PathLike = "auto",
    texdir: PathLike = "auto",
    root: Optional[PathLike] = None,
    match: str = "name",                 # "name" | "order"
    layout: str = "auto",                # "horizontal" | "vertical" | "auto"
    gap: int = 20,
    bg: Tuple[int, int, int] = (255, 255, 255),
    label_left: Optional[str] = None,    # None => auto basename(left), "" => disable, else text
    label_right: Optional[str] = None,   # same
    no_labels: bool = False,
    prefix: str = "cmp_",
    caption: str = "index",              # "index" | "filename"
    title: str = "Panel comparisons",
    pdf_mode: str = "fullpage",          # "fullpage" | "grid"
    grid_cols: int = 2,
    grid_rows: int = 3,
    grid_gap: str = r"0.02\textwidth",
    verbose: bool = True,
    provenance: bool = True,
    provenance_dir: Optional[PathLike] = None,
    provenance_tag: Optional[str] = None,
    provenance_hash_files: bool = False,
) -> PanelComparisonResult:
    """
    Merge two PNG sets into panel comparisons and generate LaTeX.

    Parameters
    ----------
    left, right : PathLike
        Directories containing PNGs.
    out : PathLike
        Output directory for merged PNGs. Default: "auto".
        Special value: "auto" => derive output dirs based on left/right names.
    texdir : PathLike
        Output directory for LaTeX files. Default: "auto".
        Special value: "auto" => derive output dirs based on left/right names.
    root : Optional[PathLike]
        Only used when out="auto" and/or texdir="auto". If provided, auto outputs
        go under this root directory. If None, uses current working directory.
    match : {"name","order"}
        Pairing strategy:
          - "name": pair by identical filename (recommended)
          - "order": pair by sorted order, uses min(n_left, n_right)
    layout : {"horizontal","vertical","auto"}
        "auto" chooses horizontal vs vertical once based on the first matched pair.
    gap : int
        Pixel gap between panels.
    bg : (int,int,int)
        Background RGB color for canvas/gap.
    label_left, label_right : Optional[str]
        Label text. Tri-state:
          - None => auto-derived from directory basename
          - ""   => disable that side only
          - text => use provided text
    no_labels : bool
        Disable all labels.
    prefix : str
        Prefix for output PNG filenames.
    caption : {"index","filename"}
        LaTeX caption mode for per-panel captions.
    title : str
        Title for compare.tex.
    pdf_mode : {"fullpage","grid"}
        LaTeX layout:
          - fullpage: one panel per page
          - grid: multiple panels per page
    grid_cols, grid_rows : int
        Grid dimensions for pdf_mode="grid".
    grid_gap : str
        TeX dimension for spacing between grid items.
    verbose : bool
        Print progress.

    Provenance
    ----------
    provenance : bool
        If True, write out_root/PROVENANCE.json.
    provenance_dir : Optional[PathLike]
        If provided, also write a versioned provenance JSON here for git tracking.
    provenance_tag : Optional[str]
        Optional tag appended to versioned provenance filename.
    provenance_hash_files : bool
        If True, compute SHA256 for each paired input file (slower but strongest).

    Returns
    -------
    PanelComparisonResult
    """
    left = Path(left)
    right = Path(right)

    out_dir, tex_dir = _resolve_out_tex_dirs(left, right, out=out, texdir=texdir, root=root)

    if match not in ("name", "order"):
        raise ValueError("match must be 'name' or 'order'")
    if layout not in ("horizontal", "vertical", "auto"):
        raise ValueError("layout must be 'horizontal', 'vertical', or 'auto'")
    if caption not in ("index", "filename"):
        raise ValueError("caption must be 'index' or 'filename'")
    if pdf_mode not in ("fullpage", "grid"):
        raise ValueError("pdf_mode must be 'fullpage' or 'grid'")

    left_files = sorted(left.glob("*.png"), key=_natural_key)
    right_files = sorted(right.glob("*.png"), key=_natural_key)
    if not left_files:
        raise FileNotFoundError(f"No PNGs found in left dir: {left}")
    if not right_files:
        raise FileNotFoundError(f"No PNGs found in right dir: {right}")

    # Labels
    if no_labels:
        labels: Tuple[Optional[str], Optional[str]] = (None, None)
    else:
        labels = (_resolve_label(label_left, left), _resolve_label(label_right, right))

    # Build pairs
    pairs: list[tuple[Path, Path, str]] = []
    if match == "name":
        right_map = {p.name: p for p in right_files}
        missing = []
        for lp in left_files:
            rp = right_map.get(lp.name)
            if rp is None:
                missing.append(lp.name)
            else:
                pairs.append((lp, rp, lp.stem))
        if verbose and missing:
            print("WARNING: missing matches in right for:")
            for m in missing[:25]:
                print("  ", m)
            if len(missing) > 25:
                print(f"  ...and {len(missing) - 25} more")
        if not pairs:
            raise RuntimeError("No matched pairs found. Try match='order'.")
    else:
        n = min(len(left_files), len(right_files))
        if verbose and len(left_files) != len(right_files):
            print(f"WARNING: different counts left={len(left_files)} right={len(right_files)}; using n={n}")
        for i in range(n):
            pairs.append((left_files[i], right_files[i], f"{i:03d}_{left_files[i].stem}"))

    # Resolve layout="auto" once (based on first pair)
    resolved_layout = layout
    if layout == "auto":
        resolved_layout = _choose_auto_layout(pairs[0][0], pairs[0][1])
        if verbose:
            print(f"Auto layout chose: {resolved_layout}")

    # Determine a single "output root" for provenance
    out_root = out_dir.parent if out_dir.name == "merged_panels" else out_dir

    # Provenance run id
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    args_dict = dict(
        left=str(left),
        right=str(right),
        out=str(out),
        texdir=str(texdir),
        root=str(root) if root is not None else None,
        match=match,
        layout=layout,
        gap=gap,
        bg=list(bg),
        label_left=label_left,
        label_right=label_right,
        no_labels=no_labels,
        prefix=prefix,
        caption=caption,
        title=title,
        pdf_mode=pdf_mode,
        grid_cols=grid_cols,
        grid_rows=grid_rows,
        grid_gap=grid_gap,
        provenance=provenance,
        provenance_dir=str(provenance_dir) if provenance_dir is not None else None,
        provenance_tag=provenance_tag,
        provenance_hash_files=provenance_hash_files,
    )

    provenance_path = None
    provenance_versioned_path = None
    if provenance:
        provenance_path, provenance_versioned_path = _write_provenance_json(
            out_root=out_root,
            left_dir=left,
            right_dir=right,
            out_dir=out_dir,
            tex_dir=tex_dir,
            args_dict=args_dict,
            pairs=pairs,
            resolved_layout=resolved_layout,
            run_id=run_id,
            provenance_dir=Path(provenance_dir) if provenance_dir is not None else None,
            provenance_tag=provenance_tag,
            provenance_hash_files=provenance_hash_files,
            verbose=verbose,
        )

    # Merge
    out_dir.mkdir(parents=True, exist_ok=True)
    merged_files: list[Path] = []
    for i, (lp, rp, stem) in enumerate(pairs, start=1):
        out_name = f"{prefix}{i:03d}_{stem}.png"
        out_path = out_dir / out_name
        _merge_pair(
            lp, rp, out_path,
            gap=gap,
            bg=bg,
            labels=labels,
            layout=resolved_layout,
        )
        merged_files.append(out_path)
        if verbose:
            print(f"[{i:03d}/{len(pairs):03d}] {out_path.name}")

    if verbose:
        print(f"\nMerged PNGs written to: {out_dir.resolve()}")

    # LaTeX
    tex_dir.mkdir(parents=True, exist_ok=True)
    merged_rel = _relpath_posix(tex_dir, out_dir)

    figlist_path = tex_dir / "figlist.tex"
    compare_path = tex_dir / "compare.tex"
    _write_figlist_tex(
        figlist_path,
        merged_rel_from_texdir=merged_rel,
        merged_files=merged_files,
        caption_mode=caption,
        pdf_mode=pdf_mode,
        grid_cols=grid_cols,
        grid_rows=grid_rows,
        grid_gap=grid_gap,
    )

    # comparison line in the PDF title
    compare_line = f"{left.name}  vs  {right.name}"
    _write_compare_tex(compare_path, title, compare_line)


    if verbose:
        print(f"LaTeX written to: {tex_dir.resolve()}")
        print("\nBuild PDF with:")
        print(f"  cd {tex_dir}")
        print("  pdflatex compare.tex")
        print("  pdflatex compare.tex")

    return PanelComparisonResult(
        out_dir=out_dir,
        tex_dir=tex_dir,
        merged_files=merged_files,
        n_left=len(left_files),
        n_right=len(right_files),
        n_pairs=len(pairs),
        match_mode=match,
        layout=resolved_layout,
        pdf_mode=pdf_mode,
        provenance_path=provenance_path,
        provenance_versioned_path=provenance_versioned_path,
    )


# -------------------------
# Auto output dir helpers
# -------------------------

def _slugify(name: str, *, maxlen: int = 80) -> str:
    """
    Filesystem-safe slug.
    Keeps letters, digits, underscore, dash, dot. Collapses everything else to '_'.
    """
    s = name.strip()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("._-")
    return (s[:maxlen] if s else "unnamed")


def _auto_dirs(left: Path, right: Path, root: Optional[Path]) -> tuple[Path, Path]:
    l = _slugify(left.name)
    r = _slugify(right.name)
    base = Path(root) if root is not None else Path.cwd()
    root_dir = base / f"_cmp_{l}__VS__{r}"
    return root_dir / "merged_panels", root_dir / "tex"


def _resolve_out_tex_dirs(
    left: Path,
    right: Path,
    *,
    out: PathLike,
    texdir: PathLike,
    root: Optional[PathLike],
) -> tuple[Path, Path]:
    out_is_auto = (isinstance(out, str) and out == "auto")
    tex_is_auto = (isinstance(texdir, str) and texdir == "auto")

    if out_is_auto or tex_is_auto:
        auto_out, auto_tex = _auto_dirs(left, right, root=Path(root) if root is not None else None)
        out_dir = auto_out if out_is_auto else Path(out)
        tex_dir = auto_tex if tex_is_auto else Path(texdir)
        return out_dir, tex_dir

    return Path(out), Path(texdir)


# -------------------------
# Layout auto helper
# -------------------------

def _choose_auto_layout(a_path: Path, b_path: Path, target_aspect: float = 1.3) -> str:
    """
    Choose "horizontal" or "vertical" based on the first pair's implied canvas aspect.

    We estimate aspect ratios for the two possible canvases:
      horizontal: (wa + wb) / max(ha, hb)
      vertical  : max(wa, wb) / (ha + hb)

    Then pick whichever is closer to target_aspect (default ~1.3), measured in log space.
    """
    from PIL import Image

    with Image.open(a_path) as a, Image.open(b_path) as b:
        wa, ha = a.size
        wb, hb = b.size

    aspect_h = (wa + wb) / max(ha, hb)
    aspect_v = max(wa, wb) / (ha + hb)

    dh = abs(math.log(aspect_h / target_aspect))
    dv = abs(math.log(aspect_v / target_aspect))

    return "horizontal" if dh <= dv else "vertical"


# -------------------------
# Provenance helpers
# -------------------------

def _git_info(path: Path) -> dict:
    """
    Return git metadata for the repo containing `path`, or {} if not in a git repo.

    `path` may be a file or directory.
    """
    try:
        path = Path(path).resolve()
        if path.is_file():
            path = path.parent

        root = subprocess.check_output(
            ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()

        commit = subprocess.check_output(
            ["git", "-C", root, "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()

        branch = subprocess.check_output(
            ["git", "-C", root, "rev-parse", "--abbrev-ref", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()

        dirty = bool(
            subprocess.check_output(
                ["git", "-C", root, "status", "--porcelain"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
        )

        return {
            "repo_root": root,
            "commit": commit,
            "branch": branch,
            "dirty": dirty,
        }
    except Exception:
        return {}



def _sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk_size)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _write_provenance_json(
    *,
    out_root: Path,
    left_dir: Path,
    right_dir: Path,
    out_dir: Path,
    tex_dir: Path,
    args_dict: dict,
    pairs: list[tuple[Path, Path, str]],
    resolved_layout: str,
    run_id: str,
    provenance_dir: Optional[Path],
    provenance_tag: Optional[str],
    provenance_hash_files: bool,
    verbose: bool,
) -> tuple[Path, Optional[Path]]:
    """
    Write provenance JSON into out_root/PROVENANCE.json and optionally into provenance_dir.

    Returns (primary_path, versioned_path_or_None).
    """
    now = datetime.now(timezone.utc)
    host = socket.gethostname()

    geoflows_repo = _git_info(Path(__file__).resolve())
    local_repo = _git_info(Path.cwd().resolve())

    # Basic counts (fast) and optional hashing (slow)
    pairs_list = []
    for lp, rp, stem in pairs:
        # stat once each where possible
        lp_exists = lp.exists()
        rp_exists = rp.exists()
        lp_stat = lp.stat() if lp_exists else None
        rp_stat = rp.stat() if rp_exists else None

        entry = {
            "left": lp.name,
            "right": rp.name,
            "stem": stem,
            "left_rel": str(lp.relative_to(left_dir)) if _is_relative_to(lp, left_dir) else str(lp),
            "right_rel": str(rp.relative_to(right_dir)) if _is_relative_to(rp, right_dir) else str(rp),
            "left_size": lp_stat.st_size if lp_stat else None,
            "right_size": rp_stat.st_size if rp_stat else None,
            "left_mtime": lp_stat.st_mtime if lp_stat else None,
            "right_mtime": rp_stat.st_mtime if rp_stat else None,
        }
        if provenance_hash_files and lp_exists and rp_exists:
            entry["left_sha256"] = _sha256(lp)
            entry["right_sha256"] = _sha256(rp)
        pairs_list.append(entry)

    prov = {
        "run_id": run_id,
        "timestamp_utc": now.isoformat(),
        "hostname": host,
        "cwd": str(Path.cwd().resolve()),
        "python": {
            "executable": str(Path(os.sys.executable).resolve()),
            "version": os.sys.version,
        },
        "git": {
            "geoflows": geoflows_repo,
            "local_repo": local_repo,
        },
        "inputs": {
            "left_dir": str(left_dir.resolve()),
            "right_dir": str(right_dir.resolve()),
            "n_left_png": len(list(left_dir.glob("*.png"))),
            "n_right_png": len(list(right_dir.glob("*.png"))),
        },
        "outputs": {
            "out_root": str(out_root.resolve()),
            "merged_dir": str(out_dir.resolve()),
            "tex_dir": str(tex_dir.resolve()),
        },
        "parameters": args_dict,
        "resolved_layout": resolved_layout,
        "pairs": pairs_list,
    }

    out_root.mkdir(parents=True, exist_ok=True)
    primary_path = out_root / "PROVENANCE.json"
    primary_path.write_text(json.dumps(prov, indent=2), encoding="utf-8")

    if verbose:
        print(f"Wrote provenance: {primary_path}")

    versioned_path: Optional[Path] = None
    if provenance_dir is not None:
        provenance_dir.mkdir(parents=True, exist_ok=True)

        tag = ""
        if provenance_tag:
            tag = f"__{_slugify(provenance_tag, maxlen=40)}"

        versioned_name = f"PROVENANCE__{run_id}{tag}.json"
        versioned_path = provenance_dir / versioned_name
        versioned_path.write_text(json.dumps(prov, indent=2), encoding="utf-8")

        if verbose:
            print(f"Wrote versioned provenance: {versioned_path}")

    return primary_path, versioned_path


def _is_relative_to(p: Path, base: Path) -> bool:
    try:
        p.relative_to(base)
        return True
    except Exception:
        return False


# -------------------------
# Internal helpers
# -------------------------

def _natural_key(p: Path):
    """Sort key that treats digit runs as integers (so 2 < 10)."""
    import re as _re
    s = p.name
    return [int(t) if t.isdigit() else t.lower() for t in _re.split(r"(\d+)", s)]


def _relpath_posix(from_dir: Path, to_dir: Path) -> str:
    """Relative path from from_dir to to_dir, with forward slashes for LaTeX."""
    rel = os.path.relpath(to_dir.resolve(), start=from_dir.resolve())
    return Path(rel).as_posix()


def _resolve_label(user_value: Optional[str], fallback_dir: Path) -> Optional[str]:
    """
    Tri-state label resolution:
      - None  => auto-derive from directory basename
      - ""    => explicitly disabled (no label)
      - other => use provided text
    """
    if user_value is None:
        return fallback_dir.name
    if user_value == "":
        return None
    return user_value


def _merge_pair(
    a_path: Path,
    b_path: Path,
    out_path: Path,
    gap: int,
    bg: Tuple[int, int, int],
    labels: Tuple[Optional[str], Optional[str]],
    layout: str,
) -> None:
    # Local import keeps Pillow dependency isolated.
    from PIL import Image, ImageDraw, ImageFont

    def load_font(size: int) -> ImageFont.ImageFont:
        for font_name in ["DejaVuSans.ttf", "Arial.ttf", "Helvetica.ttf"]:
            try:
                return ImageFont.truetype(font_name, size=size)
            except Exception:
                pass
        return ImageFont.load_default()

    def add_label(img: Image.Image, text: str, pad: int = 10) -> Image.Image:
        draw = ImageDraw.Draw(img)
        font = load_font(size=max(14, img.height // 30))

        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

        x0, y0 = pad, pad
        x1, y1 = x0 + tw + 2 * pad, y0 + th + 2 * pad

        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        o = ImageDraw.Draw(overlay)
        o.rectangle([x0, y0, x1, y1], fill=(0, 0, 0, 140))
        o.text((x0 + pad, y0 + pad), text, font=font, fill=(255, 255, 255, 255))

        return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    def resize_to_height(img: Image.Image, h: int) -> Image.Image:
        if img.height == h:
            return img
        w = int(round(img.width * (h / img.height)))
        return img.resize((w, h), Image.LANCZOS)

    def resize_to_width(img: Image.Image, w: int) -> Image.Image:
        if img.width == w:
            return img
        h = int(round(img.height * (w / img.width)))
        return img.resize((w, h), Image.LANCZOS)

    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB")

    if layout == "horizontal":
        target_h = min(a.height, b.height)
        a = resize_to_height(a, target_h)
        b = resize_to_height(b, target_h)

        if labels[0]:
            a = add_label(a, labels[0])
        if labels[1]:
            b = add_label(b, labels[1])

        canvas = Image.new("RGB", (a.width + gap + b.width, target_h), bg)
        canvas.paste(a, (0, 0))
        canvas.paste(b, (a.width + gap, 0))

    elif layout == "vertical":
        target_w = min(a.width, b.width)
        a = resize_to_width(a, target_w)
        b = resize_to_width(b, target_w)

        if labels[0]:
            a = add_label(a, labels[0])
        if labels[1]:
            b = add_label(b, labels[1])

        canvas = Image.new("RGB", (target_w, a.height + gap + b.height), bg)
        canvas.paste(a, (0, 0))
        canvas.paste(b, (0, a.height + gap))

    else:
        raise ValueError(f"Unknown layout: {layout}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, optimize=True)


def _write_figlist_tex(
    figlist_path: Path,
    merged_rel_from_texdir: str,
    merged_files: list[Path],
    caption_mode: str,
    pdf_mode: str,
    grid_cols: int,
    grid_rows: int,
    grid_gap: str,
) -> None:
    lines: list[str] = []
    lines.append("% Auto-generated by geoflows.frame_tools.panel_compare\n\n")

    def caption_for(i: int, img: Path) -> str:
        if caption_mode == "filename":
            return img.stem.replace("_", r"\_")
        return f"Comparison {i:03d}"

    if pdf_mode == "fullpage":
        lines.append("% Mode: fullpage (one panel per page)\n\n")
        for i, img in enumerate(merged_files, start=1):
            img_ref = f"{merged_rel_from_texdir}/{img.name}"
            cap = caption_for(i, img)

            lines.append(r"\begin{figure}[p]" + "\n")
            lines.append(r"  \centering" + "\n")
            lines.append(
                r"  \includegraphics[width=\textwidth,height=0.9\textheight,keepaspectratio]{"
                + img_ref
                + "}\n"
            )
            lines.append(r"  \caption{" + cap + "}\n")
            lines.append(r"\end{figure}" + "\n")
            lines.append(r"\clearpage" + "\n\n")

    elif pdf_mode == "grid":
        if grid_cols < 1 or grid_rows < 1:
            raise ValueError("grid_cols and grid_rows must be >= 1")
        per_page = grid_cols * grid_rows

        lines.append(f"% Mode: grid ({grid_cols}x{grid_rows} = {per_page} panels per page)\n\n")
        lines.append(r"\newlength{\panelw}" + "\n")
        lines.append(
            rf"\setlength{{\panelw}}{{\dimexpr(\linewidth - {grid_cols - 1}\relax*{grid_gap})/{grid_cols}\relax}}"
            + "\n\n"
        )

        for page_start in range(0, len(merged_files), per_page):
            chunk = merged_files[page_start : page_start + per_page]

            lines.append(r"\begin{figure}[p]" + "\n")
            lines.append(r"  \centering" + "\n")

            for k, img in enumerate(chunk):
                idx = page_start + k + 1
                img_ref = f"{merged_rel_from_texdir}/{img.name}"
                cap = caption_for(idx, img)

                lines.append(rf"  \begin{{minipage}}[t]{{\panelw}}" + "\n")
                lines.append(r"    \centering" + "\n")
                lines.append(rf"    \includegraphics[width=\linewidth]{{{img_ref}}}" + "\n")
                lines.append(rf"    {{\scriptsize {cap}}}" + "\n")
                lines.append(r"  \end{minipage}" + "\n")

                is_last_in_row = ((k + 1) % grid_cols == 0)
                if not is_last_in_row and (k != len(chunk) - 1):
                    lines.append(rf"  \hspace{{{grid_gap}}}" + "\n")
                if is_last_in_row and (k != len(chunk) - 1):
                    lines.append(r"\vspace{0.8ex}" + "\n\n")

            first_i = page_start + 1
            last_i = page_start + len(chunk)
            lines.append(rf"  \caption{{Comparisons {first_i:03d}--{last_i:03d}}}" + "\n")
            lines.append(r"\end{figure}" + "\n")
            lines.append(r"\clearpage" + "\n\n")

    else:
        raise ValueError(f"Unknown pdf_mode: {pdf_mode}")

    figlist_path.parent.mkdir(parents=True, exist_ok=True)
    figlist_path.write_text("".join(lines), encoding="utf-8")


def _write_compare_tex(compare_path: Path, title: str, subtitle: str) -> None:
    def tex_escape(s: str) -> str:
        return (
            s.replace("\\", r"\textbackslash{}")
             .replace("_", r"\_")
             .replace("#", r"\#")
             .replace("%", r"\%")
             .replace("&", r"\&")
             .replace("{", r"\{")
             .replace("}", r"\}")
        )

    subtitle_tex = tex_escape(subtitle)

    tex = rf"""\documentclass[11pt]{{article}}
\usepackage[margin=0.5in]{{geometry}}
\usepackage{{graphicx}}
\usepackage{{caption}}

\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{6pt}}

\begin{{document}}

\section*{{{title}}}
{{\small\emph{{{subtitle_tex}}}}}

\input{{figlist.tex}}

\end{{document}}
"""
    compare_path.parent.mkdir(parents=True, exist_ok=True)
    compare_path.write_text(tex, encoding="utf-8")


