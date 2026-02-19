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
    # Frame range
    start_frame: int = 0,
    stop_frame: Optional[int] = None,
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

    start_frame
        First frame number in the sequence to include (default: 0).

    stop_frame
        Last frame number in the sequence to include (inclusive). If None,
        ffmpeg will process frames until it runs out (default: None).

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

    ValueError
        If start_frame/stop_frame are invalid.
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
            start_frame=start_frame,
            stop_frame=stop_frame,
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
            start_frame=start_frame,
            stop_frame=stop_frame,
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


def _range_args(*, start_frame: int, stop_frame: Optional[int]) -> list[str]:
    """
    Build ffmpeg arguments to select a range of numbered images.

    Uses:
      -start_number <start_frame>
      -frames:v <N>   (when stop_frame is provided)
    """
    if start_frame < 0:
        raise ValueError("start_frame must be >= 0")
    if stop_frame is not None and stop_frame < start_frame:
        raise ValueError("stop_frame must be >= start_frame (inclusive range)")

    args: list[str] = ["-start_number", str(start_frame)]
    if stop_frame is not None:
        nframes = stop_frame - start_frame + 1
        args += ["-frames:v", str(nframes)]
    return args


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
    start_frame: int,
    stop_frame: Optional[int],
) -> Path:
    palette = workdir / "palette.png"
    yflag = "-y" if overwrite else "-n"

    range_args = _range_args(start_frame=start_frame, stop_frame=stop_frame)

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
                *range_args,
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
                *range_args,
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
    start_frame: int,
    stop_frame: Optional[int],
) -> Path:
    yflag = "-y" if overwrite else "-n"

    range_args = _range_args(start_frame=start_frame, stop_frame=stop_frame)

    # Your original filter: enforce even dimensions for H.264
    # (Some encoders require width/height divisible by 2)
    vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"

    cmd = [
        "ffmpeg",
        yflag,
        "-framerate",
        str(fps),
        *range_args,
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
