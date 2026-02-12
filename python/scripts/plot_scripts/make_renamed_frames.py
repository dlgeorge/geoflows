"""
rename_frames_local.py
======================

Small local driver for:

    geoflows.frame_tools.rename_frameindex2time

Edit the USER SETTINGS section below, then run:

    python rename_frames_local.py

This script:

- Imports geoflows.frame_tools
- Calls rename_frameindex2time()
- Copies frame files into a new subdirectory
- Renames them so the numeric portion represents PHYSICAL TIME

Expected input files
--------------------
frame00000.png
frame00001.png
frame00002.png
...

Original files are NOT modified.

------------------------------------------------------------
USER SETTINGS
------------------------------------------------------------

dt : float
    Time between successive frames.

input_unit : {"sec","min","hr"}
    Units of dt.

output_unit : {"sec","min","hr"}
    Units to express time in output filenames.

input_dir : str
    Directory containing frames.

out_dir : str or None
    Output directory (relative to input_dir).
    If None → named_by_<output_unit>

out_interval : int or None
    If set, keep only times divisible by this integer.
    Example:
        output_unit="min"
        out_interval=10
    keeps 0,10,20,... minutes

dry_run : bool
    If True, do not copy files — just report.

------------------------------------------------------------
"""

import geoflows.frame_tools.frame_rename as fr


# ==========================================================
# USER SETTINGS
# ==========================================================

dt = 600.0                # seconds between frames
input_unit = "sec"
output_unit = "min"

# directory containing frame*.png
input_dir = "../mapview_domain_h/frames/frames__V30k11__T6hrs_3level_SIR_5m__mapview_domain_h__2025-12-31/png/"          

out_dir = "./V30k11-2025-12-31"           # None → named_by_min

in_basename = "frame"
ext = ".png"

out_interval = None      # e.g., 10 to keep every 10 minutes
dry_run = False

# ==========================================================
# RUN
# ==========================================================

result = fr.rename_frameindex2time(
    dt=dt,
    input_unit=input_unit,
    output_unit=output_unit,
    in_basename=in_basename,
    ext=ext,
    input_dir=input_dir,
    out_dir=out_dir,
    out_interval=out_interval,
    dry_run=dry_run,
    verbose=True,
)

print("\nSummary:")
print(result)
