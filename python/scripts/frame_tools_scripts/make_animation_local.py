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

Typical usage patterns
----------------------

GIF (reasonable size):
    kind = "gif"
    fps = 6
    scale = 1200

High-quality MP4:
    kind = "mp4"
    fps = 6
    crf = 18
"""

import geoflows.frame_tools as gt


# ----------------------------------------------------------------------
# USER SETTINGS
# ----------------------------------------------------------------------

kind = "gif"          # "gif" or "mp4"
fps = 6               # frames per second
pattern = "frame%05d.png"
workdir = "."         # directory containing frames

# ---- GIF options ----
scale = 1200          # 1200, 1600, or 0 (full resolution, huge)
dither = "bayer"
bayer_scale = 5

# ---- MP4 options ----
crf = 18              # lower = higher quality
preset = "medium"
pix_fmt = "yuv420p"
faststart = True

# ---- Shared ----
overwrite = True
cleanup_intermediates = True


# ----------------------------------------------------------------------
# RUN
# ----------------------------------------------------------------------

if kind == "gif":
    out = "movie.gif"

elif kind == "mp4":
    out = "movie.mp4"

else:
    raise ValueError("kind must be 'gif' or 'mp4'")


gt.make_animation(
    kind=kind,
    fps=fps,
    out=out,
    pattern=pattern,
    workdir=workdir,
    # GIF
    scale=scale,
    dither=dither,
    bayer_scale=bayer_scale,
    # MP4
    crf=crf,
    preset=preset,
    pix_fmt=pix_fmt,
    faststart=faststart,
    # Shared
    overwrite=overwrite,
    cleanup_intermediates=cleanup_intermediates,
)

print(f"Created {out}")
