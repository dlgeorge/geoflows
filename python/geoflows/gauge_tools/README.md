# geoflows.gauge_tools

Helpers for defining point gauges and transects of gauges in GeoClaw/D-Claw
`setrun.py` scripts.

The package is designed so that:

- a **point gauge** is added explicitly with an integer gauge number
- a **transect** expands into many gauges automatically
- the final output is directly compatible with:

```python
rundata.gaugedata.gauges

## Basic Usage in setrun.py

from geoflows.gauge_tools import GaugeSet, point, transect

gset = GaugeSet()

# Single point gauge
gset.add(point(1, 634500.0, 5378200.0, name="outlet"))

# Transect using explicit number of points
gset.add(
    transect(
        transect_id=0,
        p0=(634000.0, 5378000.0),
        p1=(635000.0, 5378000.0),
        npts=11,
        name="transect0",
    )
)

# Transect using target spacing
gset.add(
    transect(
        transect_id=42,
        p0=(634000.0, 5378500.0),
        p1=(635000.0, 5378500.0),
        spacing=25.0,
        name="cross_valley",
    )
)

rundata.gaugedata.gauges = gset.to_clawpack_gauges()

# add single point
gset.add(point(1, x, y))
gset.add(point(2000, x, y))

# can name for later metadata
point(gaugeno, x, y, t1=0.0, t2=1e10, name=None)
gset.add(point(1, 634500.0, 5378200.0, name="outlet"))

```

### Add many points from .csv file

```python

from geoflows.gauge_tools import GaugeSet, point

gset = GaugeSet()

gset.add(point(1, 634500.0, 5378200.0, name="outlet"))

gset.add_transects_from_csv(
    "input/transects.csv",
    spacing=25.0,
)

rundata.gaugedata.gauges = gset.to_clawpack_gauges()
```

### csv file formats

transect_id,x0,y0,x1,y1
transect_id,name,x0,y0,x1,y1
transect_id,name,x0,y0,x1,y1,t1,t2

### add options
 ```python
 # variable spacing
gset.add_transects_from_csv(
    "input/transects.csv",
    spacing={
        0: 20.0,
        1: 10.0,
        42: 25.0,
    },
)

# variable point numbers
gset.add_transects_from_csv(
    "input/transects.csv",
    npts={
        0: 21,
        1: 51,
        42: 101,
    },
)
```
### export options

```python

# geojson
gset.write_transects_geojson("transects.geojson")
gset.write_transects_geojson("transects.geojson", crs="EPSG:32610")

# gpkg
gset.write_transects_gpkg("transects.gpkg", layer="transects")
gset.write_transects_gpkg("transects.gpkg", layer="transects", crs="EPSG:32610")