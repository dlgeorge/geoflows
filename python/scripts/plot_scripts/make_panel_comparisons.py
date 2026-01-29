#!/usr/bin/env python3
"""
make_panel_comparisons.py

Create side-by-side (or top/bottom) panel-comparison PNGs from two directories
of PNG images, and generate a LaTeX build folder that compiles those panels
into a PDF.

This script is designed for workflows where two simulation or plotting runs
produce corresponding PNG frames (e.g. frame00010_min.png) and you want a
clean, reproducible visual comparison.

----------------------------------------------------------------------
BASIC BEHAVIOR
----------------------------------------------------------------------

• Reads PNG files from two directories:
    --left   : set A (left or top)
    --right  : set B (right or bottom)

• Pairs images either by:
    --match name   : exact filename match (default, recommended)
    --match order  : sorted order (natural numeric sort)

• Produces:
  1) Merged comparison PNGs
  2) A LaTeX build directory that assembles all panels into a PDF

----------------------------------------------------------------------
DEFAULT OUTPUT LOCATIONS
----------------------------------------------------------------------

If not explicitly specified:

  --out     = ./_merged_panels
  --texdir  = ./_tex_compare

These directories are created if they do not already exist.

----------------------------------------------------------------------
SUPPORTED FILENAME PATTERNS
----------------------------------------------------------------------

The script supports filenames with numeric indices AND suffixes, e.g.:

  frame00001.png
  frame00010_min.png
  frame00010_sec.png

Sorting uses a natural numeric sort, so:
  frame0002_min.png < frame00010_min.png

When using --match name (default), filenames must match exactly between
--left and --right (including suffixes).

----------------------------------------------------------------------
LABELS
----------------------------------------------------------------------

By default, labels are auto-derived from the basename of each input directory:

  left label  = basename(--left)
  right label = basename(--right)

To disable all labels, use:
  --no-labels

To disable only one side, pass an empty string:
  --label-left ""
  --label-right ""

----------------------------------------------------------------------
PDF / LATEX LAYOUT MODES
----------------------------------------------------------------------

--pdf-mode fullpage (default)
  One merged panel per PDF page (largest, easiest to inspect).

--pdf-mode grid
  Multiple merged panels per PDF page in a cols x rows grid.
  Defaults: --grid-cols 2, --grid-rows 3  (6 panels/page)

In grid mode, each panel has a small caption underneath (index or filename),
and the page has a range caption like "Comparisons 001--006".

----------------------------------------------------------------------
ARGUMENTS
----------------------------------------------------------------------

Required arguments
------------------
--left PATH
    Directory containing PNG images for the left/top panel.

--right PATH
    Directory containing PNG images for the right/bottom panel.


Optional arguments (with defaults)
----------------------------------

--out PATH
    Output directory for merged PNG panels.
    Default: ./_merged_panels

--texdir PATH
    Output directory for LaTeX files (compare.tex, figlist.tex).
    Default: ./_tex_compare

--match {name,order}
    Pairing strategy:
      name  : match files by identical filename (default, safest)
      order : match by sorted order, uses min(n_left, n_right)

--layout {horizontal,vertical}
    Panel layout:
      horizontal : [ left | right ]  (default)
      vertical   : [ left ]
                   [ right ]

--gap INT
    Pixel gap between panels.
    Default: 20

--bg R,G,B
    Background color for the gap and canvas.
    Default: 255,255,255 (white)

--label-left TEXT
    Label for left/top panel.
    Default: basename of --left directory.
    Use "" to disable only left label.

--label-right TEXT
    Label for right/bottom panel.
    Default: basename of --right directory.
    Use "" to disable only right label.

--no-labels
    Disable ALL labels (overrides --label-left/--label-right).

--prefix TEXT
    Filename prefix for merged PNGs.
    Default: "cmp_"

--caption {index,filename}
    Caption mode used in LaTeX:
      index    : "Comparison 001", ... (default)
      filename : use merged image stem

--title TEXT
    Title placed at the top of the LaTeX document.
    Default: "Panel comparisons"

--pdf-mode {fullpage,grid}
    LaTeX/PDF layout:
      fullpage : one panel per page (default)
      grid     : multiple panels per page

--grid-cols INT
    Columns in grid mode.
    Default: 2

--grid-rows INT
    Rows in grid mode.
    Default: 3

--grid-gap TEXDIM
    TeX dimension for spacing between grid items.
    Default: 0.02\\textwidth

----------------------------------------------------------------------
OUTPUTS
----------------------------------------------------------------------

Merged PNGs:
  _merged_panels/
    cmp_001_frame00001_min.png
    cmp_002_frame00002_min.png
    ...

LaTeX build folder:
  _tex_compare/
    compare.tex
    figlist.tex

----------------------------------------------------------------------
EXAMPLE COMMAND LINES
----------------------------------------------------------------------

Minimal (defaults for --out/--texdir; auto-derived labels):

  python make_panel_comparisons.py \
    --left V200k12_5m_SIR \
    --right V200k12_5m_2025-12-31

No labels at all:

  python make_panel_comparisons.py \
    --left V200k12_5m_SIR \
    --right V200k12_5m_2025-12-31 \
    --no-labels

Compact PDF (grid mode, 6 panels/page):

  python make_panel_comparisons.py \
    --left V200k12_5m_SIR \
    --right V200k12_5m_2025-12-31 \
    --pdf-mode grid

Even more compact (9 panels/page):

  python make_panel_comparisons.py \
    --left V200k12_5m_SIR \
    --right V200k12_5m_2025-12-31 \
    --pdf-mode grid --grid-cols 3 --grid-rows 3

----------------------------------------------------------------------
BUILDING THE PDF
----------------------------------------------------------------------

After running the script:

  cd _tex_compare
  pdflatex compare.tex
  pdflatex compare.tex   # second run recommended

----------------------------------------------------------------------
DEPENDENCIES
----------------------------------------------------------------------

Python packages:
  pillow

Install with:
  python -m pip install pillow
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


def natural_key(p: Path):
    """Sort key that treats digit runs as integers (so 2 < 10)."""
    import re
    s = p.name
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def load_font(size: int) -> ImageFont.ImageFont:
    for font_name in ["DejaVuSans.ttf", "Arial.ttf", "Helvetica.ttf"]:
        try:
            return ImageFont.truetype(font_name, size=size)
        except Exception:
            pass
    return ImageFont.load_default()


def add_label(img: Image.Image, text: str, pad: int = 10) -> Image.Image:
    """Add a semi-transparent label box in upper-left corner."""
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


def merge_pair(
    a_path: Path,
    b_path: Path,
    out_path: Path,
    gap: int,
    bg: Tuple[int, int, int],
    labels: Tuple[Optional[str], Optional[str]],
    layout: str,
) -> None:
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


def relpath_posix(from_dir: Path, to_dir: Path) -> str:
    """Relative path from from_dir to to_dir, with forward slashes for LaTeX."""
    rel = os.path.relpath(to_dir.resolve(), start=from_dir.resolve())
    return Path(rel).as_posix()


def write_figlist_tex(
    figlist_path: Path,
    merged_rel_from_texdir: str,
    merged_files: list[Path],
    caption_mode: str,
    pdf_mode: str,
    grid_cols: int,
    grid_rows: int,
    grid_gap: str,
) -> None:
    """
    Write figlist.tex.

    Modes:
      - fullpage: one figure per page
      - grid: multiple images per page in a cols x rows grid
    """
    lines: list[str] = []
    lines.append("% Auto-generated by make_panel_comparisons.py\n\n")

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
            raise SystemExit("--grid-cols and --grid-rows must be >= 1")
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
        raise SystemExit(f"Unknown --pdf-mode: {pdf_mode}")

    figlist_path.parent.mkdir(parents=True, exist_ok=True)
    figlist_path.write_text("".join(lines), encoding="utf-8")


def write_compare_tex(compare_path: Path, title: str) -> None:
    tex = rf"""\documentclass[11pt]{{article}}
\usepackage[margin=0.5in]{{geometry}}
\usepackage{{graphicx}}
\usepackage{{caption}}

\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{6pt}}

\begin{{document}}

\section*{{{title}}}

\input{{figlist.tex}}

\end{{document}}
"""
    compare_path.parent.mkdir(parents=True, exist_ok=True)
    compare_path.write_text(tex, encoding="utf-8")


def resolve_label(user_value: Optional[str], fallback_dir: Path) -> Optional[str]:
    """
    Tri-state resolution:
      - None  => auto-derive from directory basename
      - ""    => explicitly disabled (no label)
      - other => use provided text
    """
    if user_value is None:
        return fallback_dir.name
    if user_value == "":
        return None
    return user_value


def main():
    ap = argparse.ArgumentParser(
        description="Merge two PNG sets into panel comparisons and generate LaTeX."
    )

    ap.add_argument("--left", required=True, type=Path, help="Folder for set A (left/top)")
    ap.add_argument("--right", required=True, type=Path, help="Folder for set B (right/bottom)")

    ap.add_argument(
        "--out",
        type=Path,
        default=Path("_merged_panels"),
        help="Output folder for merged PNGs (default: ./_merged_panels)",
    )
    ap.add_argument(
        "--texdir",
        type=Path,
        default=Path("_tex_compare"),
        help="Output folder for LaTeX files (default: ./_tex_compare)",
    )

    ap.add_argument("--match", choices=["name", "order"], default="name")
    ap.add_argument("--layout", choices=["horizontal", "vertical"], default="horizontal")
    ap.add_argument("--gap", type=int, default=20)
    ap.add_argument("--bg", default="255,255,255", help="Background color R,G,B (default: 255,255,255)")

    ap.add_argument(
        "--label-left",
        default=None,
        help='Label for left/top panel. Default: basename of --left. Use "" to disable only left.',
    )
    ap.add_argument(
        "--label-right",
        default=None,
        help='Label for right/bottom panel. Default: basename of --right. Use "" to disable only right.',
    )
    ap.add_argument(
        "--no-labels",
        action="store_true",
        help="Disable all labels (overrides --label-left/--label-right).",
    )

    ap.add_argument("--prefix", default="cmp_")
    ap.add_argument("--caption", choices=["index", "filename"], default="index")
    ap.add_argument("--title", default="Panel comparisons")

    ap.add_argument(
        "--pdf-mode",
        choices=["fullpage", "grid"],
        default="fullpage",
        help="PDF layout: fullpage=one panel per page; grid=multiple panels per page (default: fullpage).",
    )
    ap.add_argument(
        "--grid-cols",
        type=int,
        default=2,
        help="Grid columns when --pdf-mode=grid (default: 2).",
    )
    ap.add_argument(
        "--grid-rows",
        type=int,
        default=3,
        help="Grid rows when --pdf-mode=grid (default: 3).",
    )
    ap.add_argument(
        "--grid-gap",
        default=r"0.02\textwidth",
        help=r"Spacing between grid items (TeX dimension, default: 0.02\textwidth).",
    )

    args = ap.parse_args()

    left_files = sorted(args.left.glob("*.png"), key=natural_key)
    right_files = sorted(args.right.glob("*.png"), key=natural_key)
    if not left_files:
        raise SystemExit(f"No PNGs found in --left: {args.left}")
    if not right_files:
        raise SystemExit(f"No PNGs found in --right: {args.right}")

    try:
        bg = tuple(int(x) for x in args.bg.split(","))
        if len(bg) != 3:
            raise ValueError
    except Exception:
        raise SystemExit("--bg must be like '255,255,255'")

    # Labels
    if args.no_labels:
        labels: Tuple[Optional[str], Optional[str]] = (None, None)
    else:
        labels = (
            resolve_label(args.label_left, args.left),
            resolve_label(args.label_right, args.right),
        )

    # Build pairs
    pairs: list[tuple[Path, Path, str]] = []
    if args.match == "name":
        right_map = {p.name: p for p in right_files}
        missing = []
        for lp in left_files:
            rp = right_map.get(lp.name)
            if rp is None:
                missing.append(lp.name)
            else:
                pairs.append((lp, rp, lp.stem))
        if missing:
            print("WARNING: missing matches in right for:")
            for m in missing[:25]:
                print("  ", m)
            if len(missing) > 25:
                print(f"  ...and {len(missing)-25} more")
        if not pairs:
            raise SystemExit("No matched pairs found. Try --match order.")
    else:
        n = min(len(left_files), len(right_files))
        if len(left_files) != len(right_files):
            print(f"WARNING: different counts left={len(left_files)} right={len(right_files)}; using n={n}")
        for i in range(n):
            pairs.append((left_files[i], right_files[i], f"{i:03d}_{left_files[i].stem}"))

    # Merge
    args.out.mkdir(parents=True, exist_ok=True)
    merged_files: list[Path] = []
    for i, (lp, rp, stem) in enumerate(pairs, start=1):
        out_name = f"{args.prefix}{i:03d}_{stem}.png"
        out_path = args.out / out_name
        merge_pair(
            lp, rp, out_path,
            gap=args.gap,
            bg=bg,  # type: ignore[arg-type]
            labels=labels,
            layout=args.layout,
        )
        merged_files.append(out_path)
        print(f"[{i:03d}/{len(pairs):03d}] {out_path.name}")

    print(f"\nMerged PNGs written to: {args.out.resolve()}")

    # Write LaTeX files with correct relative paths
    args.texdir.mkdir(parents=True, exist_ok=True)
    merged_rel = relpath_posix(args.texdir, args.out)

    figlist_path = args.texdir / "figlist.tex"
    compare_path = args.texdir / "compare.tex"
    write_figlist_tex(
        figlist_path,
        merged_rel,
        merged_files,
        args.caption,
        args.pdf_mode,
        args.grid_cols,
        args.grid_rows,
        args.grid_gap,
    )
    write_compare_tex(compare_path, args.title)

    print(f"LaTeX written to: {args.texdir.resolve()}")
    print("\nBuild PDF with:")
    print(f"  cd {args.texdir}")
    print("  pdflatex compare.tex")
    print("  pdflatex compare.tex")


if __name__ == "__main__":
    main()
