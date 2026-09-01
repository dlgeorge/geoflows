# D-Claw / GeoClaw Postprocessing Workflow with `geoflows`

This document summarizes the recommended postprocessing workflow for D-Claw /
GeoClaw simulations using `geoflows`.

The main goals are to:

1. preserve the completed model execution as the authoritative raw output,
2. create GIS-ready FGmax raster products,
3. retain ordinary gauge time series in their native output format,
4. compute derived discharge products for gauge transects, and
5. organize derived products by simulation run ID.

The recommended workflow uses the package-level `geoflows.gis_tools` routines
and the higher-level `make_postproc.py` driver. Older standalone FGmax and
gauge-processing utilities may remain in the repository for compatibility, but
they are not part of the recommended workflow described here.

---

## 1. Completed simulation directory

Postprocessing begins from a completed D-Claw / GeoClaw execution directory,
for example:

```text
_output_2026-03-13_UTC-2037_COMPLETE/
```

A run ID is parsed from this directory name. For the example above:

```text
2026-03-13_UTC-2037
```

Derived products are written under:

```text
postproc/
    runID-2026-03-13_UTC-2037/
```

The completed `_output_*` directory should be retained as the authoritative
numerical output from the simulation. The `postproc/` directory contains
derived products rather than replacements for the original model output.

---

## 2. Recommended high-level driver

The main run-level postprocessing driver is:

```text
scripts/pre-postproc_scripts/make_postproc.py
```

It coordinates three types of postprocessing:

```text
completed run
    |
    +-- geometry
    |
    +-- FGmax rasters
    |
    +-- gauge-transect discharge
```

Geometry and FGmax processing are enabled by default. Transect-discharge
processing is optional.

A typical invocation is:

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --crs EPSG:26910
```

If `--run-dir` is omitted, the driver can auto-detect a local
`_output_*_COMPLETE` directory.

The typical output structure is:

```text
postproc/
└── runID-2026-03-13_UTC-2037/
    ├── geometry/
    │   ├── simulation_geometry.gpkg
    │   ├── domain.geojson
    │   ├── flagregions.geojson
    │   ├── fgmax_grids.geojson
    │   └── ...
    ├── fgmax/
    │   ├── fgmax0000_<date>.tif
    │   ├── fgmax0001_<date>.tif
    │   └── ...
    ├── arrivaltimes/
    │   ├── fgmax0000_arrival_time.tif
    │   └── ...
    ├── maxdepths/
    │   ├── fgmax0000_maxh.tif
    │   └── ...
    └── gauges/
        └── discharge/
            ├── transect_0010_discharge.txt
            ├── transect_0020_discharge.txt
            └── ...
```

---

## 3. Reconstructing simulation geometry

The postprocessing driver can reconstruct GIS geometry from the exact `*.data`
files preserved in the execution directory.

This is intentionally different from simply copying the preprocessing GIS
files. The reconstructed geometry represents the configuration actually used
by that particular simulation run, even if files in the main working directory
were later edited.

The driver:

1. parses the archived `*.data` files,
2. writes `provenance/run_config.json` inside the execution directory,
3. calls `run_geometry()`, and
4. writes the reconstructed geometry under the run-specific postprocessing
   directory.

The principal geometry product is:

```text
postproc/runID-<run_id>/geometry/simulation_geometry.gpkg
```

Depending on the run configuration, the GeoPackage may contain layers such as:

```text
domain
flagregions
fgmax_grids
fgout_grids
```

Optional GeoJSON, CSV, and JSON sidecars can also be written.

---

## 4. FGmax postprocessing

FGmax output provides spatially distributed maximum and timing information from
the simulation.

The recommended package interface is:

```python
from geoflows.gis_tools.run_fgmax import run_fgmax
```

`run_fgmax()` reads:

```text
fgmax_grids.data
fgmax0000.txt
fgmax0001.txt
...
```

from the completed execution directory and creates georeferenced multiband
GeoTIFFs.

A typical call is:

```python
run_fgmax(
    run_dir="_output_2026-03-13_UTC-2037_COMPLETE",
    out_dir="postproc/runID-2026-03-13_UTC-2037/fgmax",
    run_id="2026-03-13_UTC-2037",
    crs="EPSG:26910",
)
```

The resulting files have names such as:

```text
fgmax0000_<date>.tif
fgmax0001_<date>.tif
...
```

Each GeoTIFF contains multiple FGmax quantities as named raster bands.

The CRS should be supplied explicitly for projected simulations, for example:

```text
EPSG:26910
EPSG:3740
```

---

## 5. Common FGmax bands

The exact bands depend on the FGmax configuration, and band selection is based
on the band descriptions stored in the multiband GeoTIFF.

Commonly used products include:

```text
max(h)          maximum flow depth
arrival time    inundation / flow arrival time
max(eta)        maximum surface elevation
```

The multiband GeoTIFF should generally be retained because it preserves the
complete set of FGmax output quantities in one GIS-ready file.

Individual bands can then be exported when a single-purpose raster is more
convenient for mapping, analysis, or a data release.

---

## 6. Exporting selected FGmax bands

`run_fgmax()` can export selected named bands while retaining the complete
multiband raster.

For example:

```python
run_fgmax(
    run_dir=run_dir,
    out_dir=fgmax_dir,
    run_id=run_id,
    crs="EPSG:26910",
    split_bands=False,
    export_named_bands={
        "arrival time": arrival_dir,
        "max(h)": maxdepth_dir,
    },
)
```

This produces products such as:

```text
arrivaltimes/
    fgmax0000_arrival_time.tif

maxdepths/
    fgmax0000_maxh.tif
```

The high-level `make_postproc.py` driver uses this pattern by default for
arrival-time and maximum-depth products.

### Exporting every band

If every FGmax band is needed as a separate raster, use:

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --split-all-fgmax-bands
```

or set:

```python
split_bands=True
```

when calling `run_fgmax()` directly.

For most routine postprocessing, retaining the multiband raster and exporting
only selected products is preferable to splitting every band.

---

## 7. FGmax masking and NoData

The modern FGmax routines support wetness masking and time-band masking.

The high-level driver defaults to:

```text
mask_by_wetness = True
mask_time_bands = True
mask_min_h      = False
```

Arrival-time NoData defaults to:

```text
-9999
```

These options can be changed from the command line when necessary.

For example:

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --no-mask-by-wetness
```

The default behavior is generally appropriate for standard inundation and
maximum-depth products.

---

## 8. Ordinary point gauges

D-Claw / GeoClaw writes ordinary gauge time series directly into files such as:

```text
gauge00001.txt
gauge00002.txt
...
```

These files are already self-describing ASCII time-series products and do not
require conversion by `geoflows`.

A current D-Claw gauge file has a header similar to:

```text
# gauge_id= 1 location=( ... ) num_var= 8
# Stationary gauge
# level, time, q[ 1 2 3 4 5 6 7], eta, aux[]
```

For the standard D-Claw configuration considered here, the numerical columns
are:

```text
level  time  h  hu  hv  hm  p  b_eroded  hchi  eta
```

where:

```text
h           flow depth
hu          x-momentum per unit area
hv          y-momentum per unit area
hm          solid-volume-related conserved quantity
p           basal pore-fluid pressure variable
b_eroded    eroded bed depth / bed-change quantity
hchi        coarse-particle-fraction conserved quantity
eta         free-surface elevation
```

Derived quantities such as velocity or concentration should normally be
computed by the user from the conserved variables rather than added to a
second postprocessed gauge format.

For example, where appropriate and where `h > 0`:

```text
u = hu / h
v = hv / h
m = hm / h
chi = hchi / h
```

The native `gaugeXXXXX.txt` files therefore remain the recommended numerical
time-series product for ordinary point gauges.

---

## 9. Gauge geometry and metadata from preprocessing

The numerical gauge files should be interpreted together with the GIS and
human-readable gauge definitions created during preprocessing.

For point gauges, preprocessing provides products such as:

```text
gaugepoints.gpkg
gaugepoints.csv
```

These preserve information such as:

```text
gaugeno
name
x
y
t1
t2
```

For transects, preprocessing similarly provides:

```text
transects.gpkg
transects.csv
```

The GeoPackage is the canonical geometry source. It contains the complete
oriented LineString for each transect. The CSV is a compact inspection summary
containing information such as:

```text
transect_id
name
x1
y1
x2
y2
nvertices
length
```

Thus there is normally no reason to duplicate descriptive gauge metadata in a
new postprocessed ordinary-gauge format:

```text
preprocessing GIS/CSV       simulation output
        |                         |
        |                         |
 gauge location/name        gaugeXXXXX.txt
        |                         |
        +-----------+-------------+
                    |
             interpretation
```

The preprocessing products provide spatial and descriptive context, while the
native gauge files provide the numerical time series.

---

## 10. Transect gauges

Transects differ from ordinary point gauges because the individual gauge files
are numerical samples used to construct a derived quantity: discharge across
an oriented LineString.

The gauge-number convention is:

```text
gaugeno = transect_id * 1000 + point_index
```

For example, transect 10 uses gauges:

```text
10000
10001
10002
...
```

and the corresponding raw output files are:

```text
gauge10000.txt
gauge10001.txt
gauge10002.txt
...
```

These raw files remain ordinary D-Claw / GeoClaw gauge files. Their special
meaning comes from their association with a transect geometry.

---

## 11. Transect geometry and orientation

A transect is an **oriented LineString** containing two or more vertices.

Two vertices define a straight transect. Additional vertices define a
piecewise-linear transect.

For each geometric segment with unit tangent

```text
t = (tx, ty)
```

the normal used for discharge is:

```text
n = (-ty, tx)
```

Consequently, LineString orientation determines the sign convention for
discharge.

Reversing the LineString reverses every segment tangent and normal and
therefore reverses the sign of the computed discharge.

For a multi-segment LineString, discharge is evaluated segment-by-segment using
the normal of each geometric segment. Normals are associated with LineString
segments, not individual gauges.

---

## 12. Computing transect discharge

The recommended high-level interface is:

```python
from geoflows.gis_tools.run_gauges import run_gauges
```

For example:

```python
run_gauges(
    run_dir="_output_2026-03-13_UTC-2037_COMPLETE",
    out_dir="postproc/runID-2026-03-13_UTC-2037/gauges/discharge",
    run_id="2026-03-13_UTC-2037",
    transect_ids=[10, 20],
    transects_path="geometry/transects.gpkg",
    layer="transects",
)
```

`run_gauges()`:

1. identifies the gauge files belonging to each requested transect,
2. reads the oriented transect geometry,
3. evaluates the normal flux at the gauge samples,
4. integrates the flux along each geometric segment, and
5. sums the segment contributions to obtain total transect discharge.

For a segment,

```text
qn = hu * nx + hv * ny
```

and the discharge is the line integral

```text
Q = integral(qn ds)
```

evaluated numerically from the gauge samples.

For a piecewise-linear transect:

```text
Q = Q1 + Q2 + ... + QN
```

where each `Qj` is evaluated using the normal belonging to geometric segment
`j`.

The output is one derived time-series file per transect:

```text
transect_0010_discharge.txt
transect_0020_discharge.txt
...
```

---

## 13. Running discharge from `make_postproc.py`

Gauge-discharge processing is disabled by default.

To enable it for specified transects:

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --crs EPSG:26910 \
    --do-gauges \
    --transects-path geometry/transects.gpkg \
    --transect-ids 10 20
```

If `--do-gauges` is supplied and `--transect-ids` is omitted,
`make_postproc.py` can discover the available `transect_id` values from the
transect GeoPackage or GeoJSON.

For example:

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --do-gauges \
    --transects-path geometry/transects.gpkg
```

The default gauge-column indices assume:

```text
column 0    level
column 1    time
column 2    h
column 3    hu
column 4    hv
column 5    hm
```

These are the quantities needed by the discharge routine. The remaining native
gauge columns are retained in the raw gauge files but are not required for the
discharge calculation.

---

## 14. Recommended directory organization

A simulation project can retain preprocessing inputs, raw simulation output,
and derived postprocessing products separately:

```text
project/
├── geometry/
│   ├── gaugepoints.gpkg
│   ├── gaugepoints.csv
│   ├── transects.gpkg
│   └── transects.csv
│
├── _output_2026-03-13_UTC-2037_COMPLETE/
│   ├── *.data
│   ├── fgmax0000.txt
│   ├── fgmax0001.txt
│   ├── gauge00001.txt
│   ├── gauge10000.txt
│   ├── gauge10001.txt
│   └── ...
│
└── postproc/
    └── runID-2026-03-13_UTC-2037/
        ├── geometry/
        │   └── simulation_geometry.gpkg
        ├── fgmax/
        │   └── fgmaxXXXX_<date>.tif
        ├── arrivaltimes/
        │   └── fgmaxXXXX_arrival_time.tif
        ├── maxdepths/
        │   └── fgmaxXXXX_maxh.tif
        └── gauges/
            └── discharge/
                └── transect_XXXX_discharge.txt
```

This separation is intentional:

```text
geometry/      user-defined preprocessing geometry
_output_*/     authoritative raw simulation output
postproc/      derived run-specific products
```

---

## 15. Conceptual postprocessing flow

```text
                 PREPROCESSING
                      |
          +-----------+-----------+
          |                       |
   gaugepoints.gpkg          transects.gpkg
   gaugepoints.csv           transects.csv
          |                       |
          +-----------+-----------+
                      |
                 setrun.py
                      |
                      v
              D-Claw / GeoClaw
                      |
                      v
       _output_<run_id>_COMPLETE
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
       *.data      fgmax*.txt   gauge*.txt
          |           |           |
          |           |           +------------------+
          |           |                              |
          v           v                              v
    run_geometry   run_fgmax                ordinary point gauges
          |           |                     retained as native
          |           |                     gaugeXXXXX.txt
          |           |
          |           +----------------------+
          |                                  |
          v                                  v
 simulation_geometry.gpkg             multiband FGmax TIFF
                                             |
                                  +----------+----------+
                                  |                     |
                                  v                     v
                           arrival-time TIFF     max-depth TIFF

 transect gauge*.txt + oriented transects.gpkg
                      |
                      v
                  run_gauges
                      |
                      v
             transect discharge
```

---

## 16. Quick-reference commands

### Full standard postprocessing

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --crs EPSG:26910
```

This creates geometry, multiband FGmax rasters, arrival-time rasters, and
maximum-depth rasters.

### Auto-detect the run directory

```bash
python make_postproc.py --crs EPSG:26910
```

### Skip geometry

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --no-geometry
```

### Skip FGmax

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --no-fgmax
```

### Split every FGmax band

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --split-all-fgmax-bands
```

### Compute selected transect discharges

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --do-gauges \
    --transects-path geometry/transects.gpkg \
    --transect-ids 10 20
```

### Auto-discover transect IDs

```bash
python make_postproc.py \
    --run-dir _output_2026-03-13_UTC-2037_COMPLETE \
    --do-gauges \
    --transects-path geometry/transects.gpkg
```

---

## 17. Current conventions to remember

1. **The completed `_output_*` directory is the authoritative raw simulation
   output.** Postprocessing creates derived products rather than replacing the
   original output.

2. **Postprocessing products are organized by run ID.**

   ```text
   postproc/runID-<run_id>/
   ```

3. **Geometry is reconstructed from the exact `*.data` files archived with the
   run** when creating run-specific geometry products.

4. **FGmax multiband GeoTIFFs are the primary complete raster products.**
   Selected bands such as arrival time and maximum depth may also be exported
   as single-band GeoTIFFs.

5. **Ordinary gauge time series remain in native `gaugeXXXXX.txt` format.**
   No additional ordinary-gauge conversion is required.

6. **Gauge spatial/descriptive metadata comes from preprocessing.**
   Point-gauge and transect GeoPackages are the canonical geometry sources;
   CSV files provide compact human-readable summaries.

7. **Transect gauges are ordinary gauges used as samples along an oriented
   LineString.**

8. **Transect IDs determine gauge-number families.**

   ```text
   gaugeno = transect_id * 1000 + point_index
   ```

9. **Transect discharge is a derived product.** It is integrated
   segment-by-segment using the orientation and normal of each LineString
   segment.

10. **Reversing a transect LineString reverses the sign of discharge.**

11. **Derived variables need not be added to ordinary gauge files.** Quantities
    such as `u`, `v`, `m`, or `chi` can be computed from the native conserved
    variables when needed.

12. **Legacy standalone FGmax and gauge-processing scripts are not part of the
    recommended workflow** unless a specific legacy task requires them.
