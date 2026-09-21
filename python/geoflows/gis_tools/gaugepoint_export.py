#!/usr/bin/env python3
"""
gaugepoint_export.py

Export a canonical GeoPackage point-gauge layer to a human-readable CSV.

The GeoPackage geometry is authoritative. Point coordinates are derived
from each Point geometry rather than copied from x/y attribute columns.

Expected GeoPackage
-------------------
Each feature represents one gauge point and must have:

    geometry      Point
    gaugeno       unique integer gauge number

For backward compatibility, the exporter will also accept:

    fid
    id

as the gauge-number field if gaugeno is absent.

Optional:

    name
    t1
    t2

CSV output
----------
Writes:

    gaugeno,name,x,y

If t1 and/or t2 are present in the GeoPackage, they are also written.

Examples
--------
Explicit output:

    python -m geoflows.gis_tools.gaugepoint_export \
        gaugepoints_20260813.gpkg gaugepoints_20260813.csv

Automatic companion filename:

    python -m geoflows.gis_tools.gaugepoint_export \
        gaugepoints_20260813.gpkg

which writes:

    gaugepoints_20260813.csv
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import geopandas as gpd


def export_gaugepoints_csv(
    infile: str | Path,
    outfile: str | Path | None = None,
    *,
    layer: str = "gaugepoints",
) -> Path:
    """Export point gauges from a GeoPackage layer to CSV."""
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
        raise ValueError("Gauge-point inspection output must be a .csv file")

    # Request the underlying feature IDs as the DataFrame index when
    # possible. This supports older GeoPackages where the gauge number was
    # implicitly the GeoPackage FID rather than a normal attribute column.
    try:
        gdf = gpd.read_file(infile, layer=layer, fid_as_index=True)
        fid_from_index = True
    except (TypeError, ValueError):
        gdf = gpd.read_file(infile, layer=layer)
        fid_from_index = False

    if gdf.empty:
        raise ValueError(f"No features found in {infile}, layer={layer!r}")

    fields = {str(col).strip().lower(): col for col in gdf.columns}

    id_col = None
    for candidate in ("gaugeno", "fid", "id"):
        if candidate in fields:
            id_col = fields[candidate]
            break

    if id_col is None and not fid_from_index:
        raise ValueError(
            f"{infile}, layer={layer!r} must contain one of these gauge "
            "number columns: gaugeno, fid, or id, or expose GeoPackage FIDs"
        )

    name_col = fields.get("name")
    t1_col = fields.get("t1")
    t2_col = fields.get("t2")

    records = []
    seen_ids: set[int] = set()

    for irow, row in gdf.iterrows():
        try:
            if id_col is not None:
                gaugeno = int(row[id_col])
            else:
                gaugeno = int(irow)
        except Exception as exc:
            source = id_col if id_col is not None else "GeoPackage FID"
            raise ValueError(
                f"{infile}, layer={layer!r}, feature {irow}: "
                f"could not parse gauge number from {source!r}"
            ) from exc

        if gaugeno in seen_ids:
            raise ValueError(
                f"Duplicate gaugeno={gaugeno} in "
                f"{infile}, layer={layer!r}"
            )
        seen_ids.add(gaugeno)

        geom = row.geometry
        if geom is None or geom.is_empty:
            raise ValueError(f"gaugeno={gaugeno}: geometry is empty")

        if geom.geom_type != "Point":
            raise ValueError(
                f"gaugeno={gaugeno}: expected Point geometry, "
                f"got {geom.geom_type}"
            )

        name = ""
        if name_col is not None:
            value = row[name_col]
            if value is not None and str(value).strip() not in ("", "nan"):
                name = str(value).strip()

        rec = {
            "gaugeno": gaugeno,
            "name": name,
            "x": float(geom.x),
            "y": float(geom.y),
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

    records.sort(key=lambda rec: rec["gaugeno"])

    fieldnames = ["gaugeno", "name", "x", "y"]
    if t1_col is not None:
        fieldnames.append("t1")
    if t2_col is not None:
        fieldnames.append("t2")

    outfile.parent.mkdir(parents=True, exist_ok=True)
    with outfile.open("w", newline="", encoding="utf-8") as fobj:
        writer = csv.DictWriter(fobj, fieldnames=fieldnames)
        writer.writeheader()

        for rec in records:
            out = {
                "gaugeno": rec["gaugeno"],
                "name": rec["name"],
                "x": f"{rec['x']:.16g}",
                "y": f"{rec['y']:.16g}",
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
            "Export a canonical point-gauge GeoPackage layer "
            "to a human-readable CSV companion file."
        )
    )

    parser.add_argument(
        "infile",
        type=Path,
        help="Input .gpkg containing point gauge geometry.",
    )

    parser.add_argument(
        "outfile",
        type=Path,
        nargs="?",
        help="Output .csv. If omitted, uses the input basename with .csv.",
    )

    parser.add_argument(
        "--layer",
        default="gaugepoints",
        help="Input GeoPackage layer (default: gaugepoints).",
    )

    args = parser.parse_args()

    outfile = export_gaugepoints_csv(
        args.infile,
        args.outfile,
        layer=args.layer,
    )

    gdf = gpd.read_file(args.infile, layer=args.layer)

    print(f"Input: {args.infile}")
    print(f"Layer: {args.layer}")
    print(f"CRS: {gdf.crs}")
    print(f"Gauge points: {len(gdf)}")
    print(f"Wrote: {outfile}")


if __name__ == "__main__":
    main()
