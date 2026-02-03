"""
make_animation.py

Create animations (GIF or MP4) from sequential PNG frames using ffmpeg.

Primary entry point:
    make_animation(kind="gif" or "mp4", ...)

Assumptions:
    - Frames are named by an ffmpeg-compatible pattern, default: frame%05d.png
    - ffmpeg is installed and on PATH

Typical usage:
    from geoflows.frame_tools.make_animation import make_animation

    # GIF
    make_animation(kind="gif", fps=6, scale=1200, out="movie.gif")

    # MP4
    make_animation(kind="mp4", fps=6, crf=18, out="movie.mp4")
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Literal, Union, Optional


AnimKind = Literal["gif", "mp4"]
PathLike = Union[str, Path]


def make_animation(
    *,
    kind: AnimKind = "gif",
    fps: int = 6,
    out: PathLike | None = None,
    pattern: str = "frame%05d.png",
    workdir: PathLike | None = None,
    # GIF options
    scale: int = 1200,
    dither: str = "bayer",
    bayer_scale: int = 5,
    # MP4 options
    crf: int = 18,
    preset: str = "medium",
    pix_fmt: str = "yuv420p",
    faststart: bool = True,
    # Shared
    overwrite: bool = True,
    cleanup_intermediates: bool = True,
) -> Path:
    """
    Make an animation from PNG frames.

    Parameters
    ----------
    kind
        "gif" or "mp4" (default: "gif")

    fps
        Frames per second (default: 6)

    out
        Output filename. If None, defaults to "movie.gif" or "movie.mp4"
        depending on kind.

    pattern
        ffmpeg input pattern (default: "frame%05d.png")

    workdir
        Directory containing frames. If None, uses current directory.

    GIF-specific
    ------------
    scale
        Output width in pixels for GIF:
          - 1200 (default)
          - 1600
          - 0 = full resolution (WARNING: huge GIF)

    dither, bayer_scale
        Passed into paletteuse for GIF.

    MP4-specific
    ------------
    crf
        H.264 CRF (default: 18). Lower = higher quality, larger file.

    preset
        x264 preset (default: "medium"). "slow" -> better compression, slower.

    pix_fmt
        Pixel format (default: "yuv420p") for broad compatibility.

    faststart
        If True, add +faststart for web-friendly MP4.

    Returns
    -------
    Path
        Path to the output file.

    Raises
    ------
    RuntimeError
        If ffmpeg is missing or the ffmpeg command fails.
    """
    _require_ffmpeg()

    workdir_path = Path(workdir) if workdir is not None else Path.cwd()

    if out is None:
        out = "movie.gif" if kind == "gif" else "movie.mp4"
    out_path = Path(out)

    if kind == "gif":
        return _make_gif(
            fps=fps,
            out=out_path,
            scale=scale,
            pattern=pattern,
            workdir=workdir_path,
            dither=dither,
            bayer_scale=bayer_scale,
            overwrite=overwrite,
            cleanup_intermediates=cleanup_intermediates,
        )

    if kind == "mp4":
        return _make_mp4(
            fps=fps,
            crf=crf,
            out=out_path,
            pattern=pattern,
            workdir=workdir_path,
            preset=preset,
            pix_fmt=pix_fmt,
            faststart=faststart,
            overwrite=overwrite,
        )

    raise ValueError(f"Unsupported kind={kind!r}. Use 'gif' or 'mp4'.")


def _require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg not found on PATH")


def _run(cmd: list[str], *, cwd: Path) -> None:
    try:
        subprocess.run(cmd, cwd=str(cwd), check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"ffmpeg command failed: {cmd}") from e


def _make_gif(
    *,
    fps: int,
    out: Path,
    scale: int,
    pattern: str,
    workdir: Path,
    dither: str,
    bayer_scale: int,
    overwrite: bool,
    cleanup_intermediates: bool,
) -> Path:
    palette = workdir / "palette.png"
    yflag = "-y" if overwrite else "-n"

    # Match your original scaling filter behavior
    if scale == 0:
        sf = f"fps={fps}"
    else:
        sf = f"fps={fps},scale={scale}:-1:flags=lanczos"

    try:
        # 1) palettegen
        _run(
            [
                "ffmpeg",
                yflag,
                "-framerate",
                str(fps),
                "-i",
                pattern,
                "-vf",
                f"{sf},palettegen",
                str(palette),
            ],
            cwd=workdir,
        )

        # 2) paletteuse
        _run(
            [
                "ffmpeg",
                yflag,
                "-framerate",
                str(fps),
                "-i",
                pattern,
                "-i",
                str(palette),
                "-filter_complex",
                f"[0:v]{sf}[x];[x][1:v]paletteuse=dither={dither}:bayer_scale={bayer_scale}",
                str(out),
            ],
            cwd=workdir,
        )
    finally:
        if cleanup_intermediates and palette.exists():
            palette.unlink()

    return out


def _make_mp4(
    *,
    fps: int,
    crf: int,
    out: Path,
    pattern: str,
    workdir: Path,
    preset: str,
    pix_fmt: str,
    faststart: bool,
    overwrite: bool,
) -> Path:
    yflag = "-y" if overwrite else "-n"

    # Your original filter: enforce even dimensions for H.264
    # (Some encoders require width/height divisible by 2)
    vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"

    cmd = [
        "ffmpeg",
        yflag,
        "-framerate",
        str(fps),
        "-i",
        pattern,
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-pix_fmt",
        pix_fmt,
        "-crf",
        str(crf),
    ]

    if faststart:
        cmd += ["-movflags", "+faststart"]

    cmd += [str(out)]

    _run(cmd, cwd=workdir)
    return out

def make_gif(
    *,
    fps: int = 6,
    out: PathLike = "movie.gif",
    scale: int = 1200,
    pattern: str = "frame%05d.png",
    workdir: PathLike | None = None,
    **kwargs,
) -> Path:
    """
    Convenience wrapper for GIF animations.
    """
    return make_animation(
        kind="gif",
        fps=fps,
        out=out,
        scale=scale,
        pattern=pattern,
        workdir=workdir,
        **kwargs,
    )


def make_mp4(
    *,
    fps: int = 6,
    crf: int = 18,
    out: PathLike = "movie.mp4",
    pattern: str = "frame%05d.png",
    workdir: PathLike | None = None,
    **kwargs,
) -> Path:
    """
    Convenience wrapper for MP4 animations.
    """
    return make_animation(
        kind="mp4",
        fps=fps,
        crf=crf,
        out=out,
        pattern=pattern,
        workdir=workdir,
        **kwargs,
    )
