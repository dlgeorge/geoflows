
#!/usr/bin/env python

"""
Batch-export single-band GeoTIFFs from fgmax GeoTIFF outputs.

Scans a directory for fgmax*.tif files and splits each multi-band
fgmax GeoTIFF into individual single-band GeoTIFFs.
"""


from pathlib import Path
from geoflows import fgmax_tools as ft

data_dir = Path(".")  # or wherever your fgmax tifs live
pattern = "fgmax*.tif"

for tif in sorted(data_dir.glob(pattern)):
    print(f"Processing {tif} ...")
    ft.export_all_bands_to_single_tifs(tif)
