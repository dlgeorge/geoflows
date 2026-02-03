import geoflows.frame_tools as pt
from pathlib import Path

pt.make_panel_comparisons(
    left="V200k12_5m_SIR",
    right="V200k12_5m_2025-12-31",
    out="auto",
    texdir="auto",
    provenance_dir=Path("_provenance"),
)


"""
make_compare.py

Create side-by-side (or stacked) panel-comparison PNGs from two frame folders,
and generate a LaTeX build directory to compile the comparisons into a PDF.

This script is intended to live *next to* the frame directories, for example:

  ./V200k12_5m_SIR/
  ./V200k12_5m_2025-12-31/
  ./make_compare.py

It is a thin wrapper around:
  geoflows.frame_tools.panel_compare.make_panel_comparisons()

All layout logic, pairing, LaTeX generation, and provenance tracking are handled
by geoflows. This script exists mainly to:
  - provide a stable, reproducible calling pattern
  - document recommended options
  - support local, versioned provenance capture

--------------------------------------------------------------------------
What gets produced (when out="auto", texdir="auto")
--------------------------------------------------------------------------

A self-contained comparison folder is created under the current directory:

  ./_cmp_<LEFT>__VS__<RIGHT>/
    merged_panels/          # merged PNG panels
      cmp_001_<stem>.png
      cmp_002_<stem>.png
      ...
    tex/                   # LaTeX build folder
      compare.tex
      figlist.tex
    PROVENANCE.json        # provenance record (if provenance=True)

The PDF title page contains:
  - a user-specified title (default: "Panel comparisons")
  - a human-readable subtitle derived from directory names:
        "<LEFT>  vs  <RIGHT>"

This subtitle is independent of the filesystem-safe folder name and is intended
for clarity in archival PDFs.

To compile the PDF:
  cd ./_cmp_<LEFT>__VS__<RIGHT>/tex
  pdflatex compare.tex
  pdflatex compare.tex

--------------------------------------------------------------------------
Pairing behavior (match)
--------------------------------------------------------------------------

match="name" (default, recommended):
  - Pairs PNGs by identical filename in both folders.
  - Missing files on the right are reported and skipped.
  - Safe for names like: frame00010_min.png (full filename is used).

match="order":
  - Pairs by natural-sorted order.
  - Uses min(n_left, n_right).

Only files matching "*.png" are considered.

--------------------------------------------------------------------------
Layout behavior (layout)
--------------------------------------------------------------------------

layout="auto" (recommended default):
  - Inspects the first matched pair and chooses:
      "horizontal" (side-by-side) or
      "vertical"   (stacked)
  - The chosen layout is used consistently for all panels.

layout="horizontal":
  - Side-by-side panels, matching heights.

layout="vertical":
  - Stacked panels, matching widths.

--------------------------------------------------------------------------
Panel labels
--------------------------------------------------------------------------

By default, labels are automatically derived from folder basenames:
  left label  = basename(left directory)
  right label = basename(right directory)

Disable all labels:
  no_labels=True

Disable only one side:
  label_left=""    # disables left label
  label_right=""   # disables right label

--------------------------------------------------------------------------
PDF formatting (pdf_mode)
--------------------------------------------------------------------------

pdf_mode="fullpage" (default):
  - One merged panel per page.

pdf_mode="grid":
  - Multiple panels per page, controlled by:
      grid_cols (default: 2)
      grid_rows (default: 3)
      grid_gap  (default: r"0.02\\textwidth")

--------------------------------------------------------------------------
Provenance / archival logging (recommended)
--------------------------------------------------------------------------

provenance=True (default) writes:
  ./_cmp_<LEFT>__VS__<RIGHT>/PROVENANCE.json

To ALSO write a versioned provenance record into your local repo for git tracking:

  provenance_dir=Path("_provenance")
  provenance_tag="SIR_vs_2025-12-31"

This produces:
  ./_provenance/PROVENANCE__<runid>__sir_vs_2025-12-31.json

The provenance record includes:
  - geoflows git commit / branch / dirty state
  - local repo git commit / branch / dirty state
  - python executable and version
  - hostname and UTC timestamp
  - resolved input/output paths
  - parameters used
  - list of matched PNG pairs (optionally with SHA256 hashes)

Set:
  provenance_hash_files=True
to include SHA256 hashes of all paired input files (slower, strongest reproducibility).

--------------------------------------------------------------------------
Typical usage
--------------------------------------------------------------------------

from pathlib import Path
import geoflows.frame_tools as pt

pt.make_panel_comparisons(
    left="V200k12_5m_SIR",
    right="V200k12_5m_2025-12-31",
    out="auto",
    texdir="auto",
    layout="auto",
    match="name",
    pdf_mode="grid",
    grid_cols=2,
    grid_rows=3,
    provenance=True,
    provenance_dir=Path("_provenance"),
    provenance_tag="SIR_vs_2025-12-31",
    provenance_hash_files=False,
)
"""
