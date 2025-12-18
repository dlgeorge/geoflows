import geoflows.fgmax_tools as ft
from pathlib import Path

"""
Extract and merge selected fgmax GeoTIFF bands.

Provides batch extraction of a specified band index and optional
merging of selected fgmax grids into a single output raster.
"""


def main(
    do_extract=True,
    do_merge=True,
    band_index=15,
    date_str="2025-06-11",
    fgmax_nos_all=[0, 1, 2, 3, 4, 5],
    fgmax_nos_merge=[3, 2, 1, 0],
    output_file=None,
    extract_output_dir=Path("."),
):
    # Ensure extract_output_dir is a Path and exists
    extract_output_dir = Path(extract_output_dir)
    extract_output_dir.mkdir(parents=True, exist_ok=True)

    # Construct default output filename if not provided
    if output_file is None and do_merge:
        fg_str = "_".join([f"{n:04d}" for n in fgmax_nos_merge])
        output_file = Path(f"merged_band{band_index}_{date_str}_fgmax{fg_str}.tif")
    elif output_file is not None:
        output_file = Path(output_file)

    if do_extract:
        ft.extract_band_all(fgmax_nos_all, date_str, band_index, output_dir=extract_output_dir)

    if do_merge:
        if output_file is None:
            raise ValueError("output_file must be provided or inferred when do_merge is True.")
        ft.merge_band_subset(
            fgmax_nos_merge,
            date_str,
            band_index,
            output_file,
            input_dir=extract_output_dir
        )

#  extract all, then merge subset
if __name__ == "__main__":
    main(
        do_extract=True,
        do_merge=False,
        band_index=15,
        date_str="2025-06-27",
        fgmax_nos_all=[0],
        fgmax_nos_merge=[3, 2, 1, 0],
        extract_output_dir="."
        # output_file=None → will be constructed from fgmax_nos_merge
    )

    main(
        do_extract=True,
        do_merge=False,
        band_index=5,
        date_str="2025-06-27",
        fgmax_nos_all=[0],
        fgmax_nos_merge=[3, 2, 1, 0],
        extract_output_dir="."
        # output_file=None → will be constructed from fgmax_nos_merge
    )

    date_str = "2025-06-11"
    main(
        do_extract=False,
        do_merge=False,
        band_index=15,
        date_str="2025-06-11",
        fgmax_nos_merge=[1, 2, 3, 0],
        extract_output_dir=".",
        output_file = "ArrivalTimes_BakerLake_"+date_str+".tif"
    )

    main(
        do_extract=False,
        do_merge=False,
        band_index=15,
        date_str="2025-06-11",
        fgmax_nos_merge=[1, 2, 3, 5, 0],
        extract_output_dir=".",
        output_file = "ArrivalTimes_BakerLake_domain"+date_str+".tif"
    )

