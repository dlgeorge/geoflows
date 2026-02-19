"""
make_animation_local.py

Small local driver for geoflows.frame_tools.make_animation.

Edit the parameters below and run:

    python make_animation_local.py

Assumptions
-----------
- Frames named like: frame00000.png, frame00001.png, ...
- ffmpeg installed and on PATH
- geoflows importable in this environment

Notes
-----
- workdir is resolved relative to THIS script (not your shell cwd).
- outputs are written to out_dir (also relative to THIS script).
"""

from pathlib import Path
import geoflows.frame_tools as gt


# ----------------------------------------------------------------------
# USER SETTINGS
# ----------------------------------------------------------------------

# Turn outputs on/off
make_gif = True
make_mp4 = True

# Frame range
start_frame = 0        # default 0
stop_frame = None      # e.g. 499 to render frames 0..499 


# Frames
pattern = "frame%05d.png"
workdir = "."              # directory containing frames (relative to this script)

# Output location (relative to this script)
out_dir = "_movies"        # will be created if missing
gif_name = "movie.gif"
mp4_name = "movie.mp4"

# Timing
fps = 6                    # frames per second

# ---- GIF options ----
scale = 1200               # 1200 (default), 1600 (clearer text), or 0 (full res, huge)
dither = "bayer"
bayer_scale = 5

# ---- MP4 options ----
crf = 18                   # lower = higher quality (16–20 typical)
preset = "medium"
pix_fmt = "yuv420p"
faststart = True

# ---- Shared ----
overwrite = True
cleanup_intermediates = True


# ----------------------------------------------------------------------
# RESOLVE PATHS RELATIVE TO THIS SCRIPT
# ----------------------------------------------------------------------

_base = Path(__file__).resolve().parent
workdir_path = (_base / workdir).resolve()

out_dir_path = (_base / out_dir).resolve()
out_dir_path.mkdir(parents=True, exist_ok=True)

gif_out = (out_dir_path / gif_name).resolve()
mp4_out = (out_dir_path / mp4_name).resolve()


# ----------------------------------------------------------------------
# RUN
# ----------------------------------------------------------------------

created = []

if make_gif:
    gt.make_animation(
        kind="gif",
        start_frame=start_frame,
        stop_frame=stop_frame,
        fps=fps,
        out=gif_out,               # absolute path
        pattern=pattern,
        workdir=workdir_path,      # absolute path
        scale=scale,
        dither=dither,
        bayer_scale=bayer_scale,
        overwrite=overwrite,
        cleanup_intermediates=cleanup_intermediates,
    )
    created.append(gif_out)

if make_mp4:
    gt.make_animation(
        kind="mp4",
        start_frame=start_frame,
        stop_frame=stop_frame,
        fps=fps,
        out=mp4_out,               # absolute path
        pattern=pattern,
        workdir=workdir_path,      # absolute path
        crf=crf,
        preset=preset,
        pix_fmt=pix_fmt,
        faststart=faststart,
        overwrite=overwrite,
        # cleanup_intermediates is ignored for mp4 in your library, harmless if omitted
    )
    created.append(mp4_out)

for p in created:
    print(f"Created {p}")
