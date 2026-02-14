"""
merge_hybrid_pdfs_local.py

local driver for:

    geoflows.frame_tools.merge_hybrid_pdfs.merge_hybrid_pdfs

Edit the parameters below and run:

    python merge_pdfs_local.py
"""

from pathlib import Path
from geoflows.frame_tools.merge_hybrid_pdfs import merge_hybrid_pdfs


# -------------------------------------------------
# Set arguments here (edit for this directory/run)
# -------------------------------------------------

frames_dir = "Baker_demming_rw10src_5m_ke-11__mapview_domain_h_PT15-2026__2022-09-13"
keep_parts = True
force = False
strict = False
verbose = True
dry_run = False


# -------------------------------------------------
# Just call the library routine
# -------------------------------------------------

merge_hybrid_pdfs(
    frames_dir=frames_dir,
    keep_parts=keep_parts,
    force=force,
    strict=strict,
    verbose=verbose,
    dry_run=dry_run,
)
