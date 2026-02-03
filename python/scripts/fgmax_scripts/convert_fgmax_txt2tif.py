
import geoflows.fgmax_tools as ft

"""
Post-process GeoClaw/D-Claw fgmax outputs into GeoTIFFs.

Reads fgmax*.txt files, checks column structure, and generates
CRS-defined, compressed GeoTIFFs for all fgmax grids in a run directory.
"""


data_dir = '../../_output_2025-09-12_COMPLETE/'

txt_path = data_dir+'fgmax0000.txt'
with open(txt_path) as f:
    first_line = f.readline()
    print(f"First line of {txt_path}:")
    print(first_line)
    print(f"Number of columns: {len(first_line.split())}")


ft.make_all_fgmax_geotiffs(
    data_dir,
    arrival_nodata=-9999,
    output_crs="EPSG:3740",
    compress="deflate"
)

