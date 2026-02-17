# geoflows/provenance_tools/buildinfo.py
from __future__ import annotations
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


def snapshot_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(Path(src).read_text())


def parse_makefile_summary(text: str) -> Dict[str, Any]:
    """
    Best-effort extraction of build knobs from a Makefile snapshot.
    """
    if not text:
        return {}

    def grab_var(name: str) -> Optional[str]:
        # matches: NAME = value   or NAME ?= value
        m = re.search(rf"^\s*{re.escape(name)}\s*(?:\?=|=)\s*(.*?)\s*$", text, re.MULTILINE)
        return m.group(1).strip() if m else None

    fc = grab_var("FC")
    fflags = grab_var("FFLAGS")
    exe = grab_var("EXE")
    outdir = grab_var("OUTDIR")

    # SOURCES block: allow backslash continuations
    sources: List[str] = []
    m = re.search(r"^\s*SOURCES\s*=\s*\\\s*$([\s\S]*?)(?:^\S|\Z)", text, re.MULTILINE)
    if m:
        body = m.group(1)
        for ln in body.splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            s = s.rstrip("\\").strip()
            if s.endswith("/"):
                continue
            if s:
                # strip leading ./ if present
                if s.startswith("./"):
                    s = s[2:]
                # strip trailing comment
                s = s.split("#", 1)[0].strip()
                if s:
                    sources.append(s)

    return {
        "fc": fc,
        "fflags": fflags,
        "exe": exe,
        "outdir": outdir,
        "custom_sources": sources,
    }
