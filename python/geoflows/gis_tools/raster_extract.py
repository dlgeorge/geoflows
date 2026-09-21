#!/usr/bin/env python3
"""
geoflows.gis_tools.raster_extract

Recursively extract named bands from existing multiband GeoTIFF products while
preserving the input directory structure beneath one or more output roots.

Example
-------
From a data-release data/ directory::

    python -m geoflows.gis_tools.raster_extract \
        MultibandModelOutput \
        --band 'max(h)' MaximumDepthMaps MaximumDepth \
        --band 'arrival time' ArrivalTimeMaps ArrivalTime

An input such as::

    MultibandModelOutput/V100k11/\
      MtAdams_MultibandOutput_V100k11_Grid-0000-runID-....tif

produces::

    MaximumDepthMaps/V100k11/\
      MtAdams_MaximumDepth_V100k11_Grid-0000-runID-....tif

    ArrivalTimeMaps/V100k11/\
      MtAdams_ArrivalTime_V100k11_Grid-0000-runID-....tif

Band selection is by GeoTIFF band description, not numerical band index.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable, Sequence

import rasterio

from .fgmax import extract_single_band


def find_band_index(input_tif: str | Path, band_name: str) -> int:
    """Return the 1-based index of *band_name* from raster band descriptions."""
    input_tif = Path(input_tif)
    with rasterio.open(input_tif) as src:
        descriptions = list(src.descriptions or [])

    matches = [i + 1 for i, desc in enumerate(descriptions) if desc == band_name]
    if not matches:
        available = [d for d in descriptions if d]
        raise ValueError(
            f"Band {band_name!r} not found in {input_tif}. "
            f"Available descriptions: {available}"
        )
    if len(matches) > 1:
        raise ValueError(
            f"Band description {band_name!r} occurs more than once in {input_tif}"
        )
    return matches[0]


def _output_name(input_name: str, product_name: str) -> str:
    """Replace the canonical MultibandOutput product token in a filename."""
    token = "_MultibandOutput_"
    replacement = f"_{product_name}_"
    if token not in input_name:
        raise ValueError(
            f"Input filename does not contain expected token {token!r}: {input_name}"
        )
    return input_name.replace(token, replacement, 1)


def extract_named_bands_recursive(
    input_root: str | Path,
    band_specs: Sequence[tuple[str, str | Path, str]],
    *,
    pattern: str = "*.tif",
    overwrite: bool = False,
    zstd_level: int = 9,
    blocksize: int = 256,
    verbose: bool = True,
) -> list[Path]:
    """
    Recursively extract named bands from GeoTIFFs below *input_root*.

    band_specs contains tuples of::

        (band_description, output_root, output_product_name)

    Relative subdirectories beneath input_root are reproduced beneath each
    output_root.
    """
    input_root = Path(input_root).resolve()
    if not input_root.is_dir():
        raise NotADirectoryError(f"Input root is not a directory: {input_root}")

    specs = [(name, Path(root).resolve(), product) for name, root, product in band_specs]
    input_tifs = sorted(p for p in input_root.rglob(pattern) if p.is_file())
    if not input_tifs:
        raise FileNotFoundError(f"No files matching {pattern!r} found under {input_root}")

    written: list[Path] = []

    for input_tif in input_tifs:
        rel_parent = input_tif.parent.relative_to(input_root)

        # Read descriptions once per source file.
        with rasterio.open(input_tif) as src:
            descriptions = list(src.descriptions or [])

        for band_name, output_root, product_name in specs:
            matches = [i + 1 for i, desc in enumerate(descriptions) if desc == band_name]
            if not matches:
                available = [d for d in descriptions if d]
                raise ValueError(
                    f"Band {band_name!r} not found in {input_tif}. "
                    f"Available descriptions: {available}"
                )
            if len(matches) > 1:
                raise ValueError(
                    f"Band description {band_name!r} occurs more than once in {input_tif}"
                )
            band_index = matches[0]

            dest_dir = output_root / rel_parent
            dest_dir.mkdir(parents=True, exist_ok=True)
            output_tif = dest_dir / _output_name(input_tif.name, product_name)

            if output_tif.exists() and not overwrite:
                raise FileExistsError(
                    f"Output already exists: {output_tif}\n"
                    "Use --overwrite to replace existing files."
                )

            extract_single_band(
                input_tif,
                output_tif,
                band_index=band_index,
                force_best_compression=True,
                compress=None,
                zstd_level=zstd_level,
                blocksize=blocksize,
            )
            written.append(output_tif)

            if verbose:
                print(
                    f"[raster_extract] {input_tif.relative_to(input_root)}: "
                    f"{band_name!r} (band {band_index}) -> {output_tif}"
                )

    return written


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Recursively extract named bands from multiband GeoTIFFs while "
            "preserving their relative directory structure."
        )
    )
    parser.add_argument("input_root", type=Path, help="Root directory containing multiband GeoTIFFs.")
    parser.add_argument(
        "--band",
        nargs=3,
        action="append",
        metavar=("DESCRIPTION", "OUTPUT_ROOT", "PRODUCT_NAME"),
        required=True,
        help=(
            "Band description, output root, and filename product token. "
            "May be supplied more than once."
        ),
    )
    parser.add_argument("--pattern", default="*.tif", help="Recursive filename pattern (default: *.tif).")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing output files.")
    parser.add_argument("--zstd-level", type=int, default=9, help="ZSTD compression level (default: 9).")
    parser.add_argument("--blocksize", type=int, default=256, help="Tile block size (default: 256).")
    parser.add_argument("--quiet", action="store_true", help="Suppress per-file progress messages.")
    args = parser.parse_args()

    written = extract_named_bands_recursive(
        args.input_root,
        [(name, root, product) for name, root, product in args.band],
        pattern=args.pattern,
        overwrite=args.overwrite,
        zstd_level=args.zstd_level,
        blocksize=args.blocksize,
        verbose=not args.quiet,
    )

    if not args.quiet:
        print(f"[raster_extract] wrote {len(written)} file(s)")


if __name__ == "__main__":
    main()
