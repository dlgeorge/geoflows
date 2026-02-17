from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional


def snapshot_file(src: Path, dst: Path) -> None:
    src = Path(src)
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text())


def _strip_inline_comment(s: str) -> str:
    # Remove inline comments, e.g. OUTDIR = _output  # Directory for output
    return s.split("#", 1)[0].rstrip()


def _collapse_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())


def _parse_assignment_value(text: str, name: str) -> Optional[str]:
    """
    Parse a make-style var assignment:
        NAME = value
        NAME ?= value

    Returns the raw value (not yet normalized), or None.
    """
    m = re.search(
        rf"^\s*{re.escape(name)}\s*(?:\?=|=)\s*(.*?)\s*$",
        text,
        re.MULTILINE,
    )
    return m.group(1) if m else None


def _parse_multiline_value(text: str, name: str) -> Optional[str]:
    """
    Parse a variable assignment that may span multiple lines via trailing backslashes.
    Example:
        FFLAGS ?= -O ... \
              -std=legacy ...
    """
    # Match the assignment line first
    m = re.search(
        rf"^\s*{re.escape(name)}\s*(?:\?=|=)\s*(.*?)\s*$",
        text,
        re.MULTILINE,
    )
    if not m:
        return None

    # Starting line index
    start = m.start()
    # Get the whole line plus any following indented continuation lines.
    # We stop when we hit a non-indented line that looks like a new make statement.
    # (heuristic: starts in column 0 with a non-whitespace char).
    lines = text[start:].splitlines()
    if not lines:
        return None

    collected: List[str] = []
    # First line: take everything after NAME (?=|=)
    first_val = m.group(1)
    collected.append(first_val)

    # If the first line doesn't end with '\', we're done.
    if not _strip_inline_comment(first_val).rstrip().endswith("\\"):
        return "\n".join(collected)

    # Otherwise, collect subsequent indented lines until continuation stops.
    # Indented lines are typical for continuation.
    for ln in lines[1:]:
        if not ln.strip():
            # keep blank lines out (they don't add content)
            continue
        if re.match(r"^\S", ln):
            # new non-indented statement -> stop
            break
        collected.append(ln)

        # stop once a line doesn't end with '\'
        if not _strip_inline_comment(ln).rstrip().endswith("\\"):
            break

    return "\n".join(collected)


def _normalize_scalar(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    v = _strip_inline_comment(value)
    v = _collapse_ws(v)
    return v


def _normalize_multiline_flags(value: Optional[str]) -> Optional[str]:
    """
    Normalize a possibly multi-line continuation block:
    - strip comments
    - remove trailing '\' and join into a single line
    - collapse whitespace
    """
    if value is None:
        return None

    parts: List[str] = []
    for ln in value.splitlines():
        s = _strip_inline_comment(ln).strip()
        if not s:
            continue
        if s.endswith("\\"):
            s = s[:-1].rstrip()
        parts.append(s)

    return _collapse_ws(" ".join(parts))


def parse_makefile_summary(text: str) -> Dict[str, Any]:
    if not text:
        return {}

    # Scalars
    fc = _normalize_scalar(_parse_assignment_value(text, "FC"))
    exe = _normalize_scalar(_parse_assignment_value(text, "EXE"))
    outdir = _normalize_scalar(_parse_assignment_value(text, "OUTDIR"))

    # FFLAGS often spans lines
    fflags_raw = _parse_multiline_value(text, "FFLAGS")
    if fflags_raw is None:
        # fall back to single-line parse
        fflags_raw = _parse_assignment_value(text, "FFLAGS")
    fflags = _normalize_multiline_flags(fflags_raw)

    # SOURCES block: match "SOURCES = \\" (optionally with trailing spaces)
    # then take indented/continued lines until a new non-indented statement.
    sources: List[str] = []
    m = re.search(r"^\s*SOURCES\s*=\s*\\\s*$", text, re.MULTILINE)
    if m:
        after = text[m.end():].splitlines()
        for ln in after:
            if not ln.strip():
                continue
            if re.match(r"^\S", ln):
                # new statement (include, VAR=, target:, etc.)
                break
            s = _strip_inline_comment(ln).strip()
            if not s:
                continue
            if s.endswith("\\"):
                s = s[:-1].rstrip()
            # drop trailing comma if any (some styles use it)
            s = s.rstrip(",").strip()
            if not s:
                continue
            if s.startswith("./"):
                s = s[2:]
            sources.append(s)

    return {
        "fc": fc,
        "fflags": fflags,
        "exe": exe,
        "outdir": outdir,
        "custom_sources": sources,
    }


def snapshot_makefile_setrun_and_summarize(
    *,
    app_dir: Path,
    prov_dir: Path,
    makefile_name: str = "Makefile",
    setrun_name: str = "setrun.py",
) -> Dict[str, Any]:
    app_dir = Path(app_dir)
    prov_dir = Path(prov_dir)
    prov_dir.mkdir(parents=True, exist_ok=True)

    out: Dict[str, Any] = {}

    makefile_src = app_dir / makefile_name
    if makefile_src.exists():
        make_dst = prov_dir / "Makefile.snapshot"
        snapshot_file(makefile_src, make_dst)
        out["makefile_snapshot"] = str(make_dst.relative_to(prov_dir.parent))
        out.update(parse_makefile_summary(make_dst.read_text()))

    setrun_src = app_dir / setrun_name
    if setrun_src.exists():
        setrun_dst = prov_dir / "setrun.py.snapshot"
        snapshot_file(setrun_src, setrun_dst)
        out["setrun_snapshot"] = str(setrun_dst.relative_to(prov_dir.parent))

    return out
