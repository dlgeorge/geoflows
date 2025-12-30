#!/usr/bin/env python3
from __future__ import annotations

import sys
import glob
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Optional, Iterable, Tuple

from xml.etree.ElementTree import Element, SubElement, tostring
import xml.dom.minidom as minidom

try:
    import yaml
except ImportError:
    raise SystemExit("Missing dependency: pyyaml. Install: pip install pyyaml")

try:
    import rasterio
except ImportError:
    raise SystemExit("Missing dependency: rasterio. Install: pip install rasterio")


# ---------------- FGMAX band naming (your logic) ---------------- #

def get_band_names(num_fgmax_val: int) -> list[str]:
    if num_fgmax_val == 1:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "arg max(h)", "arrival time", "max(eta)"
        ]
    elif num_fgmax_val == 2:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "max(speed)", "arg max(h)", "arg max(speed)",
            "arrival time", "max(eta)"
        ]
    elif num_fgmax_val == 5:
        return [
            "x", "y", "AMR Level", "b",
            "max(h)", "max(speed)", "max(momentum)", "max(momentum flux)", "min(h)",
            "arg max(h)", "arg max(speed)", "arg max(momentum)", "arg max(momentum flux)", "arg min(h)",
            "arrival time", "max(eta)"
        ]
    else:
        raise ValueError(f"Unsupported num_fgmax_val: {num_fgmax_val}")


FGMAX_DEFS = {
    "x": ("X coordinate of grid cell center.", "meters (projected) or degrees (geographic)"),
    "y": ("Y coordinate of grid cell center.", "meters (projected) or degrees (geographic)"),
    "AMR Level": ("Adaptive mesh refinement (AMR) level associated with the value recorded at the cell.", "dimensionless"),
    "b": ("Basal topography elevation.", "meters"),
    "max(h)": ("Maximum modeled flow depth over the simulation.", "meters"),
    "min(h)": ("Minimum modeled flow depth over the simulation.", "meters"),
    "max(speed)": ("Maximum modeled flow speed (velocity magnitude) over the simulation.", "meters per second"),
    "max(momentum)": ("Maximum modeled momentum magnitude over the simulation.", "meters squared per second"),
    "max(momentum flux)": ("Maximum modeled momentum flux magnitude over the simulation.", "meters cubed per second squared"),
    "arg max(h)": ("Time (elapsed since initiation) when max(h) occurred.", "seconds"),
    "arg min(h)": ("Time (elapsed since initiation) when min(h) occurred.", "seconds"),
    "arg max(speed)": ("Time (elapsed since initiation) when max(speed) occurred.", "seconds"),
    "arg max(momentum)": ("Time (elapsed since initiation) when max(momentum) occurred.", "seconds"),
    "arg max(momentum flux)": ("Time (elapsed since initiation) when max(momentum flux) occurred.", "seconds"),
    "arrival time": ("Time (elapsed since initiation) when flow first arrives at the cell. NoData indicates no arrival within the simulated time window.", "seconds"),
    "max(eta)": ("Maximum free-surface elevation over the simulation (b + h).", "meters"),
}


# ---------------- Raster scanning ---------------- #

@dataclass
class RasterSummary:
    crs_text: str
    west: float
    east: float
    south: float
    north: float
    xres: float
    yres: float
    width: int
    height: int
    count: int


def _find_files(pattern: str) -> list[Path]:
    return [Path(p) for p in glob.glob(pattern, recursive=True)]


def _pick_anchor(files: list[Path], anchor: Optional[str]) -> Path:
    if anchor:
        ap = Path(anchor)
        if not ap.exists():
            raise FileNotFoundError(f"anchor_geotiff not found: {anchor}")
        return ap
    if not files:
        raise FileNotFoundError("No files matched file_glob; cannot select anchor GeoTIFF.")
    return files[0]


def _read_raster_summary(path: Path) -> RasterSummary:
    with rasterio.open(path) as ds:
        b = ds.bounds
        if ds.crs:
            epsg = ds.crs.to_epsg()
            if epsg:
                crs_text = f"EPSG:{epsg}"
            else:
                crs_text = ds.crs.to_string()
        else:
            crs_text = "Unknown"

        xres = float(ds.transform.a)
        yres = float(abs(ds.transform.e))

        return RasterSummary(
            crs_text=crs_text,
            west=float(b.left),
            east=float(b.right),
            south=float(b.bottom),
            north=float(b.top),
            xres=xres,
            yres=yres,
            width=int(ds.width),
            height=int(ds.height),
            count=int(ds.count),
        )


def _union_bounds(summaries: Iterable[RasterSummary]) -> Tuple[float, float, float, float]:
    west = min(s.west for s in summaries)
    east = max(s.east for s in summaries)
    south = min(s.south for s in summaries)
    north = max(s.north for s in summaries)
    return west, east, south, north


# ---------------- XML helpers ---------------- #

def _add_text(parent: Element, tag: str, text: Any) -> Element:
    el = SubElement(parent, tag)
    el.text = "" if text is None else str(text)
    return el


def _pretty_xml(root: Element) -> str:
    rough = tostring(root, encoding="utf-8")
    reparsed = minidom.parseString(rough)
    return reparsed.toprettyxml(indent="  ", encoding="UTF-8").decode("utf-8")


def _contact_xml(parent: Element, contact: dict, tag: str):
    block = SubElement(parent, tag)
    cntinfo = SubElement(block, "cntinfo")
    cntperp = SubElement(cntinfo, "cntperp")
    _add_text(cntperp, "cntper", contact["person"])
    _add_text(cntperp, "cntorg", contact["org"])
    _add_text(cntinfo, "cntpos", contact["position"])
    cntaddr = SubElement(cntinfo, "cntaddr")
    _add_text(cntaddr, "addrtype", contact["addrtype"])
    _add_text(cntaddr, "address", contact["address"])
    _add_text(cntaddr, "city", contact["city"])
    _add_text(cntaddr, "state", contact["state"])
    _add_text(cntaddr, "postal", contact["postal"])
    _add_text(cntinfo, "cntvoice", contact["voice"])
    _add_text(cntinfo, "cntemail", contact["email"])


def _citation_xml(parent: Element, cite: dict):
    citation = SubElement(parent, "citation")
    citeinfo = SubElement(citation, "citeinfo")

    for a in cite.get("authors", []):
        _add_text(citeinfo, "origin", a)

    _add_text(citeinfo, "pubdate", cite.get("pubdate", ""))
    _add_text(citeinfo, "title", cite.get("title", ""))
    _add_text(citeinfo, "geoform", cite.get("geoform", ""))
    if cite.get("onlink"):
        _add_text(citeinfo, "onlink", cite["onlink"])

    lwc = cite.get("larger_work_citation")
    if lwc:
        lworkcit = SubElement(citeinfo, "lworkcit")
        lci = SubElement(lworkcit, "citeinfo")
        for a in lwc.get("authors", []):
            _add_text(lci, "origin", a)
        _add_text(lci, "pubdate", lwc.get("pubdate", ""))
        _add_text(lci, "title", lwc.get("title", ""))
        if lwc.get("edition"):
            _add_text(lci, "edition", lwc["edition"])
        _add_text(lci, "geoform", lwc.get("geoform", "publication"))
        if lwc.get("onlink"):
            _add_text(lci, "onlink", lwc["onlink"])


def _keywords_xml(parent: Element, keywords: dict):
    kws = SubElement(parent, "keywords")
    for theme in keywords.get("theme", []):
        t = SubElement(kws, "theme")
        _add_text(t, "themekt", theme.get("themekt", "None"))
        for k in theme.get("themekey", []):
            _add_text(t, "themekey", k)

    place = keywords.get("place")
    if place:
        p = SubElement(kws, "place")
        _add_text(p, "placekt", place.get("placekt", "None"))
        for k in place.get("placekey", []):
            _add_text(p, "placekey", k)


def _timeperd_xml(parent: Element, timeperd: dict):
    tp = SubElement(parent, "timeperd")
    timeinfo = SubElement(tp, "timeinfo")
    sngdate = SubElement(timeinfo, "sngdate")
    _add_text(sngdate, "caldate", timeperd.get("caldate", ""))
    _add_text(tp, "current", timeperd.get("current", ""))


def _status_xml(parent: Element, status: dict):
    st = SubElement(parent, "status")
    _add_text(st, "progress", status.get("progress", "Complete"))
    _add_text(st, "update", status.get("update", "None planned"))


def _spdom_xml(parent: Element, west: float, east: float, north: float, south: float):
    spdom = SubElement(parent, "spdom")
    bounding = SubElement(spdom, "bounding")
    _add_text(bounding, "westbc", west)
    _add_text(bounding, "eastbc", east)
    _add_text(bounding, "northbc", north)
    _add_text(bounding, "southbc", south)


def _spdoinfo_xml(parent: Element, height: int, width: int, bands: int):
    spd = SubElement(parent, "spdoinfo")
    _add_text(spd, "direct", "Raster")
    rastinfo = SubElement(spd, "rastinfo")
    _add_text(rastinfo, "rasttype", "Grid Cell")
    _add_text(rastinfo, "rowcount", height)
    _add_text(rastinfo, "colcount", width)
    _add_text(rastinfo, "vrtcount", bands)


def _spref_xml(parent: Element, crs_text: str, xres: float, yres: float):
    """
    Pragmatic CRS encoding:
      - stores CRS as text under map projection name
      - stores resolution under planci/coordrep
    If you want the exact UTM block like your legacy XML, we can extend this to emit it from YAML.
    """
    spref = SubElement(parent, "spref")
    horizsys = SubElement(spref, "horizsys")
    planar = SubElement(horizsys, "planar")

    mapproj = SubElement(planar, "mapproj")
    _add_text(mapproj, "mapprojn", crs_text)

    planci = SubElement(planar, "planci")
    _add_text(planci, "plance", "row and column")
    coordrep = SubElement(planci, "coordrep")
    _add_text(coordrep, "absres", xres)
    _add_text(coordrep, "ordres", yres)
    _add_text(planci, "plandu", "meters (if projected) or degrees (if geographic)")


def _dataqual_xml(parent: Element, procdesc: str, procdate: str):
    dq = SubElement(parent, "dataqual")
    attracc = SubElement(dq, "attracc")
    _add_text(attracc, "attraccr", "n/a - model data")
    _add_text(dq, "logic", "n/a - model data")
    _add_text(dq, "complete", "n/a - model data")
    lineage = SubElement(dq, "lineage")
    procstep = SubElement(lineage, "procstep")
    _add_text(procstep, "procdesc", procdesc)
    _add_text(procstep, "procdate", procdate)


def _distinfo_xml(parent: Element, dist: dict):
    distinfo = SubElement(parent, "distinfo")
    distrib = SubElement(distinfo, "distrib")
    cntinfo = SubElement(distrib, "cntinfo")
    cntorgp = SubElement(cntinfo, "cntorgp")
    _add_text(cntorgp, "cntorg", dist.get("org", "U.S. Geological Survey - ScienceBase"))

    cntaddr = SubElement(cntinfo, "cntaddr")
    _add_text(cntaddr, "addrtype", dist.get("addrtype", "mailing address"))
    for line in dist.get("address_lines", []):
        _add_text(cntaddr, "address", line)
    _add_text(cntaddr, "city", dist.get("city", ""))
    _add_text(cntaddr, "state", dist.get("state", ""))
    _add_text(cntaddr, "postal", dist.get("postal", ""))
    if dist.get("country"):
        _add_text(cntaddr, "country", dist["country"])

    _add_text(cntinfo, "cntvoice", dist.get("voice", ""))
    _add_text(cntinfo, "cntemail", dist.get("email", ""))

    _add_text(distinfo, "distliab", dist.get("distliab", ""))

    stdorder = SubElement(distinfo, "stdorder")
    digform = SubElement(stdorder, "digform")
    digtinfo = SubElement(digform, "digtinfo")
    _add_text(digtinfo, "formname", "Digital Data")

    digtopt = SubElement(digform, "digtopt")
    onlinopt = SubElement(digtopt, "onlinopt")
    computer = SubElement(onlinopt, "computer")
    networka = SubElement(computer, "networka")
    _add_text(networka, "networkr", dist.get("networkr", ""))

    _add_text(stdorder, "fees", dist.get("fees", "None"))


def _metainfo_xml(parent: Element, metainfo: dict, contact: dict):
    mi = SubElement(parent, "metainfo")
    _add_text(mi, "metd", metainfo.get("metd", ""))
    _contact_xml(mi, contact, "metc")
    _add_text(mi, "metstdn", metainfo.get("metstdn", "FGDC Content Standard for Digital Geospatial Metadata"))
    _add_text(mi, "metstdv", metainfo.get("metstdv", "FGDC-STD-001-1998"))


def _eainfo_singleband(parent: Element, eainfo: dict):
    e = SubElement(parent, "eainfo")
    detailed = SubElement(e, "detailed")

    enttyp = SubElement(detailed, "enttyp")
    _add_text(enttyp, "enttypl", eainfo.get("enttypl", ""))
    _add_text(enttyp, "enttypd", eainfo.get("enttypd", ""))
    _add_text(enttyp, "enttypds", "Producer Defined")

    for a in eainfo.get("attrs", []):
        attr = SubElement(detailed, "attr")
        _add_text(attr, "attrlabl", a.get("label", ""))
        _add_text(attr, "attrdef", a.get("definition", ""))
        _add_text(attr, "attrdefs", "Producer Defined")

        nodata = a.get("nodata")
        if nodata:
            ad = SubElement(attr, "attrdomv")
            edom = SubElement(ad, "edom")
            _add_text(edom, "edomv", nodata.get("value", ""))
            _add_text(edom, "edomvd", nodata.get("meaning", ""))
            _add_text(edom, "edomvds", "Producer defined")

        ad2 = SubElement(attr, "attrdomv")
        rdom = SubElement(ad2, "rdom")
        if a.get("rdommin") is not None:
            _add_text(rdom, "rdommin", a["rdommin"])
        if a.get("rdommax") is not None:
            _add_text(rdom, "rdommax", a["rdommax"])
        if a.get("units"):
            _add_text(rdom, "attrunit", a["units"])
        if a.get("mres") is not None:
            _add_text(rdom, "attrmres", a["mres"])


def _eainfo_fgmax(parent: Element, eainfo: dict, num_fgmax_val: int):
    names = get_band_names(num_fgmax_val)

    e = SubElement(parent, "eainfo")
    detailed = SubElement(e, "detailed")

    enttyp = SubElement(detailed, "enttyp")
    _add_text(enttyp, "enttypl", eainfo.get("enttypl", "FGMAX"))
    _add_text(enttyp, "enttypd", eainfo.get("enttypd", "FGMAX multiband raster"))
    _add_text(enttyp, "enttypds", "Producer Defined")

    for i, name in enumerate(names, start=1):
        definition, units = FGMAX_DEFS.get(name, (f"FGMAX-derived value: {name}", ""))
        attr = SubElement(detailed, "attr")
        _add_text(attr, "attrlabl", f"Band {i}: {name}")
        _add_text(attr, "attrdef", definition)
        _add_text(attr, "attrdefs", "Producer Defined")
        if units:
            ad = SubElement(attr, "attrdomv")
            rdom = SubElement(ad, "rdom")
            _add_text(rdom, "attrunit", units)

def _crossrefs_xml(idinfo: Element, crossrefs: list[dict]):
    if not crossrefs:
        return

    for cr in crossrefs:
        if not cr.get("enabled", True):
            continue

        crossref = SubElement(idinfo, "crossref")
        citeinfo = SubElement(crossref, "citeinfo")

        for a in cr.get("authors", []):
            _add_text(citeinfo, "origin", a)

        _add_text(citeinfo, "pubdate", cr.get("pubdate", ""))
        _add_text(citeinfo, "title", cr.get("title", ""))
        _add_text(citeinfo, "geoform", cr.get("geoform", ""))

        if cr.get("othercit"):
            _add_text(citeinfo, "othercit", cr.get("othercit"))

        if cr.get("onlink"):
            _add_text(citeinfo, "onlink", cr.get("onlink"))
# ---------------- Build FGDC XML docs ---------------- #

def _build_common(root: Element, rel: dict, cite: dict, summary: RasterSummary,
                  procdesc: str, abstract: str, purpose: str):
    idinfo = SubElement(root, "idinfo")
    _citation_xml(idinfo, cite)

    descript = SubElement(idinfo, "descript")
    _add_text(descript, "abstract", abstract)
    _add_text(descript, "purpose", purpose)

    _timeperd_xml(idinfo, rel["parent"]["timeperd"])
    _status_xml(idinfo, rel["parent"]["status"])
    _spdom_xml(idinfo, summary.west, summary.east, summary.north, summary.south)
    _keywords_xml(idinfo, rel["parent"]["keywords"])
    _add_text(idinfo, "accconst", rel["parent"]["accconst"])
    _add_text(idinfo, "useconst", rel["parent"]["useconst"])
    _contact_xml(idinfo, rel["contact"], "ptcontac")
    _crossrefs_xml(idinfo, rel["parent"].get("crossrefs", []))


    _dataqual_xml(root, procdesc=procdesc, procdate=rel["metainfo"]["metd"])
    _spdoinfo_xml(root, summary.height, summary.width, summary.count)
    _spref_xml(root, summary.crs_text, summary.xres, summary.yres)

    _distinfo_xml(root, rel["distribution"])
    _metainfo_xml(root, rel["metainfo"], rel["contact"])

    def _crossrefs_xml_old(idinfo: Element, crossrefs: list[dict]):
        """
        Write FGDC <crossref> blocks under <idinfo>.
        Expected YAML shape:
        crossrefs:
            - pubdate: "2025"
            title: "..."
            geoform: "..."
            othercit: "..."
            onlink: "./path/or/url"
            authors: ["A", "B"]
        """
        if not crossrefs:
            return

        for cr in crossrefs:
            crossref = SubElement(idinfo, "crossref")
            citeinfo = SubElement(crossref, "citeinfo")

            for a in cr.get("authors", []):
                _add_text(citeinfo, "origin", a)

            _add_text(citeinfo, "pubdate", cr.get("pubdate", ""))
            _add_text(citeinfo, "title", cr.get("title", ""))
            _add_text(citeinfo, "geoform", cr.get("geoform", ""))

            if cr.get("othercit"):
                _add_text(citeinfo, "othercit", cr.get("othercit"))

            if cr.get("onlink"):
                _add_text(citeinfo, "onlink", cr.get("onlink"))




def _iter_enabled_products(cfg: dict) -> list[dict]:
    return [p for p in cfg.get("products", []) if p.get("enabled", True)]


def _resolve_pattern(base_dir: Path, pattern: str) -> str:
    return str((base_dir / pattern).resolve())


def _choose_parent_anchor_summary(cfg: dict, base_dir: Path) -> RasterSummary:
    parent = cfg["release"]["parent"]
    anchor = (parent.get("anchor_geotiff") or "").strip()

    # 1) Explicit parent anchor (if provided and exists)
    if anchor:
        anchor_path = (base_dir / anchor).resolve()
        if anchor_path.exists():
            return _read_raster_summary(anchor_path)

    # 2) Auto-pick: first enabled product's first matching raster
    enabled = _iter_enabled_products(cfg)
    if not enabled:
        raise RuntimeError("No enabled products. Enable at least one product or provide a valid parent.anchor_geotiff.")

    for prod in enabled:
        pat = _resolve_pattern(base_dir, prod["file_glob"])
        files = _find_files(pat)
        if files:
            return _read_raster_summary(files[0])

    raise FileNotFoundError("Could not find any GeoTIFFs among enabled products to use as parent anchor.")


def build_parent(cfg: dict, base_dir: Path) -> str:
    rel = cfg["release"]
    parent = rel["parent"]

    summary = _choose_parent_anchor_summary(cfg, base_dir)

    cite = {
        "authors": parent.get("authors", []),
        "pubdate": parent.get("pubdate", ""),
        "title": parent.get("title", ""),
        "geoform": parent.get("geoform", "raster digital data"),
        "onlink": parent.get("onlink", ""),
        "larger_work_citation": parent.get("larger_work_citation"),
    }

    root = Element("metadata")
    _build_common(
        root=root,
        rel=rel,
        cite=cite,
        summary=summary,
        procdesc=parent.get("procdesc", "See readme.md."),
        abstract=parent.get("abstract", ""),
        purpose=parent.get("purpose", ""),
    )
    return _pretty_xml(root)


def build_product(cfg: dict, product: dict, base_dir: Path) -> str:
    rel = cfg["release"]
    parent = rel["parent"]

    pattern = _resolve_pattern(base_dir, product["file_glob"])
    files = _find_files(pattern)
    if not files:
        raise FileNotFoundError(f"[{product['id']}] No files matched: {pattern}")

    anchor_override = (product.get("anchor_geotiff") or "").strip()
    anchor_path = None
    if anchor_override:
        anchor_path = (base_dir / anchor_override).resolve()
        if not anchor_path.exists():
            raise FileNotFoundError(f"[{product['id']}] anchor_geotiff not found: {anchor_path}")

    anchor = _pick_anchor(files, str(anchor_path) if anchor_path else None)
    anchor_sum = _read_raster_summary(anchor)

    if bool(product.get("union_bounds")) and len(files) > 1:
        sums = [_read_raster_summary(p) for p in files]
        w, e, s, n = _union_bounds(sums)
        summary = RasterSummary(
            crs_text=anchor_sum.crs_text,
            west=w, east=e, south=s, north=n,
            xres=anchor_sum.xres, yres=anchor_sum.yres,
            width=anchor_sum.width, height=anchor_sum.height,
            count=anchor_sum.count,
        )
    else:
        summary = anchor_sum

    cite = {
        "authors": parent.get("authors", []),
        "pubdate": parent.get("pubdate", ""),
        "title": f"{parent.get('title','')} — {product.get('title_suffix','')}",
        "geoform": product.get("geoform", parent.get("geoform", "raster digital data")),
        "onlink": parent.get("onlink", ""),
        "larger_work_citation": parent.get("larger_work_citation"),
    }

    root = Element("metadata")
    _build_common(
        root=root,
        rel=rel,
        cite=cite,
        summary=summary,
        procdesc=product.get("procdesc", "See readme.md."),
        abstract=product.get("abstract", ""),
        purpose=product.get("purpose", ""),
    )

    eainfo = product.get("eainfo", {})
    mode = (eainfo.get("mode") or "").lower()
    if mode == "singleband":
        _eainfo_singleband(root, eainfo)
    elif mode == "fgmax_autobands":
        num = int(product.get("fgmax", {}).get("num_fgmax_val", 5))
        _eainfo_fgmax(root, eainfo, num)

    return _pretty_xml(root)


def main(yaml_path: str):
    yaml_file = Path(yaml_path).resolve()
    base_dir = yaml_file.parent  # e.g., data/metadata_scripts/
    cfg = yaml.safe_load(yaml_file.read_text())

    outdir = (base_dir / cfg["release"]["output_dir"]).resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    # Parent always written
    (outdir / "parent.xml").write_text(build_parent(cfg, base_dir), encoding="utf-8")

    # Only enabled products written
    enabled_products = _iter_enabled_products(cfg)
    for prod in enabled_products:
        xmltxt = build_product(cfg, prod, base_dir)
        (outdir / f"{prod['id']}.xml").write_text(xmltxt, encoding="utf-8")

    print(f"Wrote metadata to: {outdir}")
    print("Files:")
    print("  parent.xml")
    for prod in enabled_products:
        print(f"  {prod['id']}.xml")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python make_fgdc_xml.py fgdc_release.yml")
    main(sys.argv[1])
