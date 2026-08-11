"""
bbox.py

Utilities for reading, representing, and writing axis-aligned bounding boxes.

A bounding box is represented internally as:

    xmin, ymin, xmax, ymax

Supported input formats
-----------------------
CSV
    Header-driven. Column order does not matter.

    Supported schemas:

        xmin,ymin,xmax,ymax

    or:

        x1,y1,x2,y2

    For x1/y1/x2/y2, the two coordinate pairs are interpreted as
    opposite corners. Minimum and maximum values are determined
    automatically.

ESRI ASCII grid
    Reads the raster header and computes the outer cell-edge extent.

    Supports:

        xllcorner / yllcorner
        xllcenter / yllcenter

    and either:

        cellsize
        cell

Vector formats
    Any vector format readable by GeoPandas, including GeoJSON,
    GeoPackage, and Shapefile. The bounding box is computed from
    the total bounds of all features.

Supported output formats
------------------------
CSV
    Writes:

        xmin,ymin,xmax,ymax

GeoJSON
    Writes a rectangular Polygon. CRS metadata is intentionally
    not written.

GeoPackage
    Writes a rectangular Polygon and stores CRS information with
    the layer.

Python examples
---------------
    from geoflows.gis_tools.bbox import BoundingBox

    bbox = BoundingBox.from_file("box.csv")

    print(bbox.xmin, bbox.ymin, bbox.xmax, bbox.ymax)

    bbox.to_geojson("box.geojson")
    bbox.to_gpkg("box.gpkg", crs="EPSG:26910")
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box


@dataclass(frozen=True)
class BoundingBox:
    """Axis-aligned bounding box."""

    xmin: float
    ymin: float
    xmax: float
    ymax: float

    def __post_init__(self) -> None:
        if self.xmin > self.xmax:
            raise ValueError("xmin must be <= xmax")
        if self.ymin > self.ymax:
            raise ValueError("ymin must be <= ymax")

    @property
    def width(self) -> float:
        return self.xmax - self.xmin

    @property
    def height(self) -> float:
        return self.ymax - self.ymin

    @property
    def polygon(self):
        """Return the bounding box as a Shapely Polygon."""
        return box(
            self.xmin,
            self.ymin,
            self.xmax,
            self.ymax,
        )

    @classmethod
    def from_corners(
        cls,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
    ) -> "BoundingBox":
        """
        Construct a BoundingBox from two opposite corners.

        Corner order does not matter.
        """
        return cls(
            xmin=min(x1, x2),
            ymin=min(y1, y2),
            xmax=max(x1, x2),
            ymax=max(y1, y2),
        )

    @classmethod
    def from_csv(cls, path: str | Path) -> "BoundingBox":
        """
        Read a bounding box from CSV.

        Column order does not matter.

        Supported header schemas are:

            xmin, ymin, xmax, ymax

        or:

            x1, y1, x2, y2
        """
        path = Path(path)

        with path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)

            if reader.fieldnames is None:
                raise ValueError(f"CSV has no header: {path}")

            row = next(reader, None)

        if row is None:
            raise ValueError(f"CSV contains no data rows: {path}")

        # Normalize header names.
        values = {
            str(key).strip().lower(): value
            for key, value in row.items()
            if key is not None
        }

        bbox_fields = {"xmin", "ymin", "xmax", "ymax"}
        corner_fields = {"x1", "y1", "x2", "y2"}

        if bbox_fields.issubset(values):
            return cls(
                xmin=float(values["xmin"]),
                ymin=float(values["ymin"]),
                xmax=float(values["xmax"]),
                ymax=float(values["ymax"]),
            )

        if corner_fields.issubset(values):
            return cls.from_corners(
                float(values["x1"]),
                float(values["y1"]),
                float(values["x2"]),
                float(values["y2"]),
            )

        raise ValueError(
            f"Unrecognized bbox CSV header in {path}. "
            "Expected xmin/ymin/xmax/ymax or x1/y1/x2/y2."
        )

    @classmethod
    def from_ascii_grid(cls, path: str | Path) -> "BoundingBox":
        """
        Read the bounding extent from an ESRI ASCII grid header.

        Both standard 'cellsize' and the alias 'cell' are accepted.
        """
        path = Path(path)

        header = {}

        # Standard ASCII grids normally have six header lines.
        # Read a few extra lines defensively, stopping once all
        # required information has been found.
        with path.open("r", encoding="utf-8") as f:
            for _ in range(10):
                line = f.readline()
                if not line:
                    break

                parts = line.split()
                if len(parts) < 2:
                    continue

                key = parts[0].strip().lower()

                recognized = {
                    "ncols",
                    "nrows",
                    "xllcorner",
                    "yllcorner",
                    "xllcenter",
                    "yllcenter",
                    "cellsize",
                    "cell",
                    "nodata_value",
                }

                if key not in recognized:
                    continue

                value = parts[1]

                if key in {"ncols", "nrows"}:
                    header[key] = int(value)
                else:
                    header[key] = float(value)

                have_xy = (
                    {"xllcorner", "yllcorner"}.issubset(header)
                    or {"xllcenter", "yllcenter"}.issubset(header)
                )

                have_cell = (
                    "cellsize" in header
                    or "cell" in header
                )

                if (
                    "ncols" in header
                    and "nrows" in header
                    and have_xy
                    and have_cell
                ):
                    break

        if "cellsize" not in header and "cell" in header:
            header["cellsize"] = header["cell"]

        required = {"ncols", "nrows", "cellsize"}
        missing = required - header.keys()

        if missing:
            raise ValueError(
                f"Missing ASCII grid header field(s): "
                f"{sorted(missing)}"
            )

        has_corner = {
            "xllcorner",
            "yllcorner",
        }.issubset(header)

        has_center = {
            "xllcenter",
            "yllcenter",
        }.issubset(header)

        if not (has_corner or has_center):
            raise ValueError(
                "ASCII grid must contain either "
                "xllcorner/yllcorner or xllcenter/yllcenter."
            )

        dx = float(header["cellsize"])
        ncols = int(header["ncols"])
        nrows = int(header["nrows"])

        if has_corner:
            xmin = float(header["xllcorner"])
            ymin = float(header["yllcorner"])
        else:
            xmin = float(header["xllcenter"]) - 0.5 * dx
            ymin = float(header["yllcenter"]) - 0.5 * dx

        xmax = xmin + ncols * dx
        ymax = ymin + nrows * dx

        return cls(
            xmin=xmin,
            ymin=ymin,
            xmax=xmax,
            ymax=ymax,
        )

    @classmethod
    def from_vector(
        cls,
        path: str | Path,
        *,
        layer: str | None = None,
    ) -> tuple["BoundingBox", object | None]:
        """
        Read the total bounds of a vector dataset.

        Returns
        -------
        bbox, crs
            BoundingBox plus the CRS reported by GeoPandas.
        """
        path = Path(path)

        if layer is None:
            gdf = gpd.read_file(path)
        else:
            gdf = gpd.read_file(path, layer=layer)

        if gdf.empty:
            raise ValueError(f"No features found in {path}")

        xmin, ymin, xmax, ymax = gdf.total_bounds

        bbox = cls(
            xmin=float(xmin),
            ymin=float(ymin),
            xmax=float(xmax),
            ymax=float(ymax),
        )

        return bbox, gdf.crs

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        *,
        layer: str | None = None,
    ) -> tuple["BoundingBox", object | None]:
        """
        Read a bounding box from a supported file.

        Returns
        -------
        bbox, crs
            CRS is None for CSV and ASCII-grid inputs unless supplied
            separately by the caller.
        """
        path = Path(path)
        suffix = path.suffix.lower()

        if suffix == ".csv":
            return cls.from_csv(path), None

        if suffix in {".asc", ".ascii"}:
            return cls.from_ascii_grid(path), None

        # Remaining formats are handled as vector datasets.
        bbox, crs = cls.from_vector(
            path,
            layer=layer,
        )

        return bbox, crs

    def to_csv(self, path: str | Path) -> Path:
        """Write xmin,ymin,xmax,ymax to CSV."""
        path = Path(path)

        path.write_text(
            "xmin,ymin,xmax,ymax\n"
            f"{self.xmin:.16g},"
            f"{self.ymin:.16g},"
            f"{self.xmax:.16g},"
            f"{self.ymax:.16g}\n",
            encoding="utf-8",
        )

        return path

    def to_geojson(self, path: str | Path) -> Path:
        """
        Write the bounding box as GeoJSON.

        CRS metadata is intentionally omitted. Coordinates are written
        exactly as stored in the BoundingBox.
        """
        path = Path(path)

        coordinates = [[
            [self.xmin, self.ymin],
            [self.xmin, self.ymax],
            [self.xmax, self.ymax],
            [self.xmax, self.ymin],
            [self.xmin, self.ymin],
        ]]

        data = {
            "type": "FeatureCollection",
            "name": path.stem,
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "xmin": self.xmin,
                        "ymin": self.ymin,
                        "xmax": self.xmax,
                        "ymax": self.ymax,
                    },
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": coordinates,
                    },
                }
            ],
        }

        path.write_text(
            json.dumps(data, indent=2) + "\n",
            encoding="utf-8",
        )

        return path

    def to_gpkg(
        self,
        path: str | Path,
        *,
        crs,
        layer: str | None = None,
    ) -> Path:
        """Write the bounding box as a CRS-aware GeoPackage layer."""
        path = Path(path)

        if crs is None:
            raise ValueError(
                "GeoPackage output requires a CRS."
            )

        if layer is None:
            layer = path.stem

        gdf = gpd.GeoDataFrame(
            {
                "xmin": [self.xmin],
                "ymin": [self.ymin],
                "xmax": [self.xmax],
                "ymax": [self.ymax],
            },
            geometry=[self.polygon],
            crs=crs,
        )

        gdf.to_file(
            path,
            layer=layer,
            driver="GPKG",
        )

        return path