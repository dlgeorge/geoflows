#!/usr/bin/env python3
"""
transect_export.py

Export a canonical GeoPackage transect layer to a human-readable CSV.

The GeoPackage geometry is authoritative. Endpoint coordinates are derived
from each LineString geometry rather than copied from coordinate attributes.

Expected GeoPackage
-------------------
Each feature represents one transect and must have:

    geometry      LineString with two or more vertices
    transect_id   unique integer identifier

Optional:

    name
    t1
    t2

CSV output
----------
Writes:

    transect_id,name,nvertices,length,x1,y1,x2,y2

If t1 and/or t2 are present in the GeoPackage, they are also written.

The first and last LineString vertices are written as (x1,y1) and (x2,y2).
The derived nvertices and length fields summarize the canonical geometry.
Thus line direction is preserved.

Examples
--------
Explicit output:

    python -m geoflows.gis_tools.transect_export \
        transects_20260813.gpkg transects_20260813.csv

Automatic companion filename:

    python -m geoflows.gis_tools.transect_export \
        transects_20260813.gpkg

which writes:

    transects_20260813.csv

Multi-layer GeoPackage:

    python -m geoflows.gis_tools.transect_export \
        geometry.gpkg transects.csv \
        --layer transects
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import geopandas as gpd


def export_transects_csv(
    infile: str | Path,
    outfile: str | Path | None = None,
    *,
    layer: str = "transects",
) -> Path:
    """Export canonical transect LineStrings from GeoPackage to inspection CSV."""
    infile = Path(infile)

    if infile.suffix.lower() != ".gpkg":
        raise ValueError(
            f"Expected GeoPackage input (.gpkg), got {infile.suffix!r}"
        )

    if outfile is None:
        outfile = infile.with_suffix(".csv")
    else:
        outfile = Path(outfile)

    if outfile.suffix.lower() != ".csv":
        raise ValueError("Transect inspection output must be a .csv file")

    gdf = gpd.read_file(infile, layer=layer)

    if gdf.empty:
        raise ValueError(f"No features found in {infile}, layer={layer!r}")

    fields = {str(col).strip().lower(): col for col in gdf.columns}

    if "transect_id" not in fields:
        raise ValueError(
            f"{infile}, layer={layer!r} lacks required column 'transect_id'"
        )

    tid_col = fields["transect_id"]
    name_col = fields.get("name")
    t1_col = fields.get("t1")
    t2_col = fields.get("t2")

    records = []
    seen_ids: set[int] = set()

    for irow, row in gdf.iterrows():
        try:
            transect_id = int(row[tid_col])
        except Exception as exc:
            raise ValueError(
                f"{infile}, layer={layer!r}, feature {irow}: "
                "could not parse transect_id"
            ) from exc

        if transect_id in seen_ids:
            raise ValueError(
                f"Duplicate transect_id={transect_id} in "
                f"{infile}, layer={layer!r}"
            )
        seen_ids.add(transect_id)

        geom = row.geometry
        if geom is None or geom.is_empty:
            raise ValueError(
                f"transect_id={transect_id}: geometry is empty"
            )
        if geom.geom_type != "LineString":
            raise ValueError(
                f"transect_id={transect_id}: expected LineString, "
                f"got {geom.geom_type}"
            )

        coords = list(geom.coords)
        if len(coords) < 2:
            raise ValueError(
                f"transect_id={transect_id}: expected at least 2 vertices, "
                f"found {len(coords)}"
            )

        name = ""
        if name_col is not None:
            value = row[name_col]
            if value is not None and str(value).strip() not in ("", "nan"):
                name = str(value).strip()

        rec = {
            "transect_id": transect_id,
            "name": name,
            "nvertices": len(coords),
            "length": float(geom.length),
            "x1": float(coords[0][0]),
            "y1": float(coords[0][1]),
            "x2": float(coords[-1][0]),
            "y2": float(coords[-1][1]),
        }

        if t1_col is not None:
            value = row[t1_col]
            if value is not None and str(value).strip() not in ("", "nan"):
                rec["t1"] = float(value)

        if t2_col is not None:
            value = row[t2_col]
            if value is not None and str(value).strip() not in ("", "nan"):
                rec["t2"] = float(value)

        records.append(rec)

    records.sort(key=lambda rec: rec["transect_id"])

    fieldnames = ["transect_id", "name", "nvertices", "length", "x1", "y1", "x2", "y2"]
    if t1_col is not None:
        fieldnames.append("t1")
    if t2_col is not None:
        fieldnames.append("t2")

    outfile.parent.mkdir(parents=True, exist_ok=True)
    with outfile.open("w", newline="", encoding="utf-8") as fobj:
        writer = csv.DictWriter(
            fobj,
            fieldnames=fieldnames,
        )
        writer.writeheader()

        for rec in records:
            out = {
                "transect_id": rec["transect_id"],
                "name": rec["name"],
                "nvertices": rec["nvertices"],
                "length": f"{rec['length']:.16g}",
                "x1": f"{rec['x1']:.16g}",
                "y1": f"{rec['y1']:.16g}",
                "x2": f"{rec['x2']:.16g}",
                "y2": f"{rec['y2']:.16g}",
            }

            if "t1" in fieldnames:
                out["t1"] = "" if "t1" not in rec else f"{rec['t1']:.16g}"
            if "t2" in fieldnames:
                out["t2"] = "" if "t2" not in rec else f"{rec['t2']:.16g}"

            writer.writerow(out)

    return outfile


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Export a canonical transect GeoPackage layer "
            "to a human-readable CSV companion file."
        )
    )

    parser.add_argument(
        "infile",
        type=Path,
        help="Input .gpkg containing transect LineStrings.",
    )

    parser.add_argument(
        "outfile",
        type=Path,
        nargs="?",
        help=(
            "Output .csv. If omitted, uses the input basename with .csv."
        ),
    )

    parser.add_argument(
        "--layer",
        default="transects",
        help="Input GeoPackage layer (default: transects).",
    )

    args = parser.parse_args()

    outfile = export_transects_csv(
        args.infile,
        args.outfile,
        layer=args.layer,
    )

    gdf = gpd.read_file(args.infile, layer=args.layer)

    print(f"Input: {args.infile}")
    print(f"Layer: {args.layer}")
    print(f"CRS: {gdf.crs}")
    print(f"Transects: {len(gdf)}")
    print(f"Wrote: {outfile}")


if __name__ == "__main__":
    main()
