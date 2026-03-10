"""
geoflows.gauge_tools

Helpers for defining point gauges and transects of gauges in GeoClaw/D-Claw
`setrun.py` scripts.

Typical usage in setrun.py
--------------------------

    from geoflows.gauge_tools import GaugeSet, point, transect

    gset = GaugeSet()

    # Single point gauge
    gset.add(point(1, 634500.0, 5378200.0, name="outlet"))

    # Transect with gauge numbers 42000, 42001, ...
    gset.add(
        transect(
            transect_id=42,
            p0=(634000.0, 5378000.0),
            p1=(635000.0, 5378000.0),
            spacing=25.0,
            name="cross_valley",
        )
    )

    rundata.gaugedata.gauges = gset.to_clawpack_gauges()

Notes
-----
- Point gauges are defined explicitly by integer gauge number.
- Transect gauges use the convention:

      gaugeno = transect_id * 1000 + point_index

  with point_index in [0, 999].

- Thus transect 42 uses gauge numbers 42000..42999.
- transect_id=0 is allowed, giving gauge numbers 00000..00999.
"""

from .core import (
    GaugeSet,
    decode_transect_gaugeno,
    encode_transect_gaugeno,
    point,
    transect,
)

__all__ = [
    "GaugeSet",
    "point",
    "transect",
    "encode_transect_gaugeno",
    "decode_transect_gaugeno",
]