# D-Claw / GeoClaw Preprocessing Workflow with `geoflows`

This document summarizes a practical preprocessing workflow for developing a new D-Claw or GeoClaw application. The emphasis is on using QGIS to define lightweight, reusable GIS geometry and `geoflows` to convert that geometry into simulation inputs.

The intended philosophy is:

- use **QGIS** for visual inspection and interactive geometry creation;
- keep lightweight **GeoPackage (`.gpkg`) files as canonical geometry inputs**;
- optionally generate **CSV companions** for easy human inspection;
- use `geoflows` to turn canonical geometry into D-Claw / GeoClaw configuration objects;
- reuse the same domain, subdomain, gauge, and transect definitions across families of simulations.

---

## 1. Initial DEM inspection in QGIS

For a new modeling problem, begin by loading the DEM in QGIS and inspecting the application area from a bird's-eye view.

Typical goals are to identify:

- the overall computational domain;
- important subdomains or refinement regions;
- source areas;
- locations where point gauges are useful;
- cross-valley or cross-channel transects where discharge or other integrated quantities will later be computed.

The geometry created at this stage should generally be lightweight vector data rather than copies of the DEM.

---

## 2. Domain and subdomain rectangles

Use QGIS to draw rectangular polygons representing the computational domain and any useful subdomains.

These rectangles can later be reused across many simulations that share the same geographic setup but differ in source parameters, material parameters, resolution, or other settings.

### Canonical format

GeoPackage is preferred because it stores the CRS with the geometry:

```text
domain_YYYYMMDD.gpkg
regions_YYYYMMDD.gpkg
```

A date or other version identifier in the filename is useful when geometry definitions evolve.

### Bounding-box conversion tools

`geoflows.gis_tools.bbox_convert` converts bounding-box information among CSV, vector, and ESRI ASCII-grid formats.

For example:

```bash
python -m geoflows.gis_tools.bbox_convert \
    domain_20260813.gpkg domain_20260813.csv
```

The CSV representation is useful for quick inspection:

```text
xmin,ymin,xmax,ymax
...
```

The GeoPackage should generally be treated as the canonical CRS-aware vector representation.

---

## 3. Point gauges

Point gauges should follow the same canonical-GIS pattern as transects.

### Creating point gauges in QGIS

1. Create a new **Point** vector layer.
2. Use the same projected CRS as the DEM and simulation geometry.
3. Add at least:

   ```text
   gaugeno
   name
   ```

   `gaugeno` is preferred because it explicitly represents the D-Claw / GeoClaw gauge number. For backward compatibility, `geoflows` also accepts `fid` or `id`.

4. Click each desired gauge location and assign its gauge number and optional name.

The point geometry is authoritative. Coordinate attributes such as `x` and `y` do not need to be maintained in the GeoPackage.

### Canonical filename

Use a version/date identifier:

```text
gaugepoints_20260813.gpkg
```

The GeoPackage is the canonical preprocessing input.

### Exporting a human-readable point-gauge CSV

The CSV is a derived inspection copy:

```bash
python -m geoflows.gis_tools.gaugepoint_export \
    gaugepoints_20260813.gpkg
```

This automatically writes:

```text
gaugepoints_20260813.csv
```

The standard CSV columns are:

```text
gaugeno,name,x,y
```

If `t1` or `t2` attributes are present, they are also exported.

The exporter obtains `x,y` directly from Point geometry and validates that:

- the layer is nonempty;
- a gauge-number field exists;
- gauge numbers are unique;
- every feature has Point geometry.

It also prints the CRS and gauge count, which helps catch an incorrectly assigned CRS.

### Reading point gauges in `setrun.py`

Preferred, canonical-GPKG input:

```python
from geoflows.gauge_tools import GaugeSet

gset = GaugeSet()

gset.add_points_from_gpkg(
    "gaugepoints_20260813.gpkg",
)

rundata.gaugedata.gauges = gset.to_clawpack_gauges()
```

CSV remains supported:

```python
gset.add_points_from_csv(
    "gaugepoints_20260813.csv",
)
```

`add_points_from_csv()` expects `x,y` plus one of `gaugeno`, `fid`, or `id`, with optional `name`, `t1`, and `t2`.

---

## 4. Creating transects in QGIS

Transects are represented as two-point LineString features.

### QGIS procedure

1. Create a new **LineString** vector layer.
2. Use the same projected CRS as the simulation geometry and DEM.
3. Add at least:

   ```text
   transect_id
   name
   ```

4. For each transect:
   - click the first endpoint;
   - click the second endpoint;
   - finish the feature;
   - assign its `transect_id` and `name`.

Each transect should contain **exactly two vertices**.

The line direction matters. If the transect goes from `p0` to `p1`, `geoflows` defines the unit tangent in that direction and the normal by a 90-degree counter-clockwise rotation:

```text
nx = -ty
ny =  tx
```

Reversing the LineString therefore reverses the sign convention for discharge.

### Canonical filename

```text
transects_20260813.gpkg
```

The GeoPackage is the canonical preprocessing input.

---

## 5. Exporting a human-readable transect CSV

Use:

```bash
python -m geoflows.gis_tools.transect_export \
    transects_20260813.gpkg
```

This creates:

```text
transects_20260813.csv
```

with:

```text
transect_id,name,x1,y1,x2,y2
```

The exporter obtains endpoint coordinates directly from the LineString geometry and validates unique IDs, LineString geometry, and exactly two vertices.

If `t1` and/or `t2` attributes are present in the GeoPackage, they are
also included in the CSV. If they are absent (or blank for a feature),
`GaugeSet.add_transects_from_gpkg()` uses the defaults:

    t1 = 0.0
    t2 = 1.0e10

The same convention applies to point gauges.

---

## 6. Creating D-Claw gauges from transects

D-Claw / GeoClaw does not intrinsically distinguish between an ordinary point gauge and a gauge belonging to a transect.

`GaugeSet` supplies that organization.

The numbering convention is:

```text
gaugeno = transect_id * 1000 + point_index
```

The current implementation uses `point_index` beginning at zero.

Thus transect 10 produces:

```text
10000
10001
10002
...
```

and transect 20 produces:

```text
20000
20001
20002
...
```

Using transect IDs such as `10, 20, 30, ...` makes these groups easy to recognize.

---

## 7. Reading canonical transects directly in `setrun.py`

For a common sampling spacing:

```python
gset.add_transects_from_gpkg(
    "transects_20260813.gpkg",
    spacing=25.0,
)
```

Alternatively:

```python
gset.add_transects_from_gpkg(
    "transects_20260813.gpkg",
    npts=51,
)
```

Specify exactly one of `spacing` or `npts`.

Different transects can use different spacings:

```python
transect_spacing = {
    10: 25.0,
    20: 25.0,
    30: 10.0,
    40: 20.0,
}

gset.add_transects_from_gpkg(
    "transects_20260813.gpkg",
    spacing=transect_spacing,
)
```

---

## 8. Combining point gauges and transect gauges

A single `GaugeSet` can contain both:

```python
from geoflows.gauge_tools import GaugeSet

gset = GaugeSet()

gset.add_points_from_gpkg(
    "gaugepoints_20260813.gpkg",
)

gset.add_transects_from_gpkg(
    "transects_20260813.gpkg",
    spacing=25.0,
)

rundata.gaugedata.gauges = gset.to_clawpack_gauges()
```

This is the preferred preprocessing pattern.

---

## 9. Transect discharge after the simulation

After the run, sampled transect locations are ordinary gauge files such as:

```text
gauge10000.txt
gauge10001.txt
gauge10002.txt
...
```

Postprocess with:

```python
from geoflows.gauge_tools.discharge import write_transect_discharge

write_transect_discharge(
    outdir="_output",
    transect_id=10,
    transects_path="transects_20260813.gpkg",
    outfile="postproc/transect_10_discharge.txt",
)
```

For each gauge,

```text
qn = hu * nx + hv * ny
```

is integrated along the transect using the trapezoidal rule.

---

## 10. Recommended directory organization

```text
application/
├── gis/
│   ├── domain_20260813.gpkg
│   ├── domain_20260813.csv
│   ├── regions_20260813.gpkg
│   ├── regions_20260813.csv
│   ├── gaugepoints_20260813.gpkg
│   ├── gaugepoints_20260813.csv
│   ├── transects_20260813.gpkg
│   └── transects_20260813.csv
├── setrun.py
├── setplot.py
└── ...
```

The important distinction is:

```text
*.gpkg   canonical GIS geometry
*.csv    derived human-readable inspection copy
```

Matching basenames/version identifiers reinforce that the files describe the same geometry snapshot.

---

## 11. Conceptual preprocessing flow

```text
DEM
 |
 v
QGIS inspection
 |
 +--> domain/subdomain polygons --------+
 |                                      |
 +--> point gauge Points ---------------+
 |                                      |
 +--> two-point transect LineStrings ---+
                                        |
                                        v
                              canonical .gpkg files
                                        |
                         +--------------+--------------+
                         |                             |
                         v                             v
                human-readable CSV                setrun.py
                  inspection                          |
                                                      v
                                               geoflows GaugeSet
                                                      |
                                                      v
                                             D-Claw / GeoClaw
                                                      |
                                                      v
                                                simulation
                                                      |
                                                      v
                                               gauge outputs
                                                      |
                                                      v
                                         discharge postprocessing
```

---

## 12. Quick-reference commands

### Domain/bounding box to CSV

```bash
python -m geoflows.gis_tools.bbox_convert \
    domain_20260813.gpkg domain_20260813.csv
```

### Point gauges to inspection CSV

```bash
python -m geoflows.gis_tools.gaugepoint_export \
    gaugepoints_20260813.gpkg
```

### Point gauges in `setrun.py`

```python
gset.add_points_from_gpkg(
    "gaugepoints_20260813.gpkg",
)
```

### Transects to inspection CSV

```bash
python -m geoflows.gis_tools.transect_export \
    transects_20260813.gpkg
```

### Transects in `setrun.py`

```python
gset.add_transects_from_gpkg(
    "transects_20260813.gpkg",
    spacing=25.0,
)
```

### Final gauge assignment

```python
rundata.gaugedata.gauges = gset.to_clawpack_gauges()
```

### Post-run discharge

```python
write_transect_discharge(
    outdir="_output",
    transect_id=10,
    transects_path="transects_20260813.gpkg",
    outfile="postproc/transect_10_discharge.txt",
)
```

---

## 13. Current conventions to remember

1. **GeoPackage is canonical.** CSV is primarily for human inspection.
2. Use matching version/date identifiers in canonical and inspection filenames.
3. Point gauges are Point features with a preferred `gaugeno` attribute.
4. Transects are two-point LineStrings with a `transect_id`.
5. Transect direction matters because it determines discharge sign.
6. Use transect IDs such as `10, 20, 30, ...`.
7. Transect gauges use:

   ```text
   gaugeno = transect_id * 1000 + point_index
   ```

8. Let `geoflows` sample transects into gauge points rather than creating those points manually in QGIS.
9. Prefer reading canonical `.gpkg` files directly from `setrun.py`.
10. Generate CSV companions from the GPKG rather than maintaining the two independently.
