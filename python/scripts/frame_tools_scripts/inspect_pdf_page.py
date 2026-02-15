#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import pikepdf

def _fmt_box(v) -> str:
    # v is usually an Array: [llx, lly, urx, ury]
    try:
        vals = [float(x) for x in v]
        w = vals[2] - vals[0]
        h = vals[3] - vals[1]
        return f"{vals}  (w={w:.3f}, h={h:.3f})"
    except Exception:
        return str(v)

def inspect(pdf_path: Path) -> None:
    with pikepdf.open(pdf_path) as pdf:
        p = pdf.pages[0]
        print(f"\n== {pdf_path} ==")

        for key in ("/MediaBox", "/CropBox", "/BleedBox", "/TrimBox", "/ArtBox"):
            if key in p:
                print(f"{key}: {_fmt_box(p[key])}")

        if "/Rotate" in p:
            print(f"/Rotate: {p['/Rotate']}")
        else:
            print("/Rotate: (none)")

        if "/UserUnit" in p:
            print(f"/UserUnit: {p['/UserUnit']}")
        else:
            print("/UserUnit: (none)")

        # Peek at beginning of content stream(s) and highlight any leading 'cm'
        contents = p.get("/Contents", None)
        if contents is None:
            print("/Contents: (none)")
            return

        # /Contents can be a single stream or an array of streams
        streams = contents if isinstance(contents, pikepdf.Array) else [contents]
        for i, sref in enumerate(streams[:3], start=1):
            s = sref.read_bytes().decode("latin-1", errors="replace")
            head = s[:500].replace("\r", "\\r").replace("\n", "\\n")
            print(f"/Contents[{i}] head: {head}")

if __name__ == "__main__":
    import sys
    for arg in sys.argv[1:]:
        inspect(Path(arg))
