"""
geoflows.gauge_tools

Helpers for defining point gauges and transects of gauges in GeoClaw/D-Claw
`setrun.py` scripts.

See README.md in this package for fuller usage examples.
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