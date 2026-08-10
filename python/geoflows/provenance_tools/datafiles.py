from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union, Optional


_RE_NP_FLOAT64 = re.compile(
    r"np\.float64\(\s*([+-]?(?:\d+\.?\d*|\d*\.?\d+)(?:[eE][+-]?\d+)?)\s*\)"
)
_RE_QUOTED_PATH = re.compile(r"'[^']*/([^'/]+)'")


def normalize_np_float64(text: str) -> str:
    return _RE_NP_FLOAT64.sub(r"\1", text)


def sanitize_quoted_paths_to_basename(text: str) -> str:
    return _RE_QUOTED_PATH.sub(r"'\1'", text)


def keep_only_kv(kv: Dict[str, Any], keys: List[str]) -> Dict[str, Any]:
    """Return a filtered kv dict containing only selected keys (if present)."""
    return {k: kv[k] for k in keys if k in kv}


def _parse_bool(tok: str) -> Optional[bool]:
    t = tok.strip()
    if t == "T":
        return True
    if t == "F":
        return False
    return None


def _parse_number(tok: str) -> Optional[Union[int, float]]:
    s = tok.strip()
    if not s:
        return None
    if re.fullmatch(r"[+-]?\d+", s):
        try:
            return int(s)
        except Exception:
            return None
    if re.fullmatch(r"[+-]?(?:\d+\.?\d*|\d*\.?\d+)(?:[eE][+-]?\d+)?", s):
        try:
            return float(s)
        except Exception:
            return None
    return None


def parse_scalar_or_list(value_str: str) -> Any:
    s = value_str.strip()
    if s == "":
        return ""
    if s == "''":
        return ""
    if "'" in s:
        items = re.findall(r"'([^']*)'", s)
        if len(items) == 1:
            return items[0]
        if len(items) > 1:
            return items
        return s

    toks = s.split()
    if len(toks) == 1:
        b = _parse_bool(toks[0])
        if b is not None:
            return b
        n = _parse_number(toks[0])
        if n is not None:
            return n
        return toks[0]

    out: List[Any] = []
    for t in toks:
        b = _parse_bool(t)
        if b is not None:
            out.append(b)
            continue
        n = _parse_number(t)
        if n is not None:
            out.append(n)
            continue
        out.append(t)
    return out


_RE_KV = re.compile(r"^(?P<val>.*?)=:\s*(?P<key>[A-Za-z0-9_]+)\s*$")


def parse_kv_lines(lines: List[str]) -> Dict[str, Any]:
    kv: Dict[str, Any] = {}
    for line in lines:
        s = line.split("#", 1)[0].rstrip()
        if not s.strip():
            continue
        m = _RE_KV.match(s)
        if not m:
            continue
        key = m.group("key").strip()
        val = m.group("val").strip()
        kv[key] = parse_scalar_or_list(val)
    return kv


def _first_number(line: str) -> str:
    s = line.split("#", 1)[0]
    m = re.search(r"[+-]?(?:\d+\.?\d*|\d*\.?\d+)(?:[eE][+-]?\d+)?", s)
    if not m:
        raise ValueError(f"No number found in line: {line}")
    return m.group(0)


def _two_ints(line: str) -> Tuple[int, int]:
    s = line.split("#", 1)[0].strip()
    toks = s.split()
    if len(toks) < 2:
        raise ValueError(f"Need 2 ints: {line}")
    return int(float(toks[0])), int(float(toks[1]))


def _two_floats(line: str) -> Tuple[float, float]:
    s = line.split("#", 1)[0].strip()
    toks = s.split()
    if len(toks) < 2:
        raise ValueError(f"Need 2 floats: {line}")
    return float(toks[0]), float(toks[1])


# ---- Specialized parsers ----

def parse_topo_data(text: str) -> Dict[str, Any]:
    lines = text.splitlines()
    kv = parse_kv_lines(lines)
    topofiles: List[Dict[str, Any]] = []

    i = 0
    while i < len(lines):
        s = lines[i].split("#", 1)[0].strip()
        m = re.fullmatch(r"'([^']+)'", s)
        if m:
            fname = m.group(1)
            j = i + 1
            topo_type = None
            while j < len(lines):
                t = lines[j].split("#", 1)[0].strip()
                if t:
                    topo_type = int(float(_first_number(t)))
                    break
                j += 1
            if topo_type is not None:
                topofiles.append({"topo_type": topo_type, "fname": fname})
                i = j + 1
                continue
        i += 1

    return {"kv": kv, "topofiles": topofiles}


def parse_qinit_dclaw_data(text: str) -> Dict[str, Any]:
    lines = text.splitlines()
    kv = parse_kv_lines(lines)
    qinitfiles: List[Dict[str, Any]] = []

    i = 0
    while i < len(lines):
        s = lines[i].split("#", 1)[0].strip()
        m = re.fullmatch(r"'([^']+)'", s)
        if m:
            fname = m.group(1)
            j = i + 1
            while j < len(lines):
                t = lines[j].split("#", 1)[0].strip()
                if t:
                    toks = t.split()
                    if len(toks) >= 2:
                        file_format = int(float(toks[0]))
                        iqinit = int(float(toks[1]))
                        qinitfiles.append(
                            {"file_format": file_format, "iqinit": iqinit, "fname": fname}
                        )
                    break
                j += 1
            i = j + 1
            continue
        i += 1

    return {"kv": kv, "qinitfiles": qinitfiles}


def parse_fgmax_grids_data(text: str) -> Dict[str, Any]:
    lines = [ln.rstrip() for ln in text.splitlines()]
    kv_all = parse_kv_lines(lines)
    kv = keep_only_kv(kv_all, ["num_fgmax_val", "num_fgmax_grids"])

    grids: List[Dict[str, Any]] = []

    i = 0
    while i < len(lines):
        s = lines[i].split("#", 1)[0].strip()
        if s and re.fullmatch(r"[+-]?\d+", s):
            try:
                fgno = int(s)
                tstart_max = float(_first_number(lines[i + 1]))
                tend_max = float(_first_number(lines[i + 2]))
                dt_check = float(_first_number(lines[i + 3]))
                min_level_check = int(float(_first_number(lines[i + 4])))
                arrival_tol = float(_first_number(lines[i + 5]))
                interp_method = int(float(_first_number(lines[i + 6])))
                point_style = int(float(_first_number(lines[i + 7])))
                nx, ny = _two_ints(lines[i + 8])
                x1, y1 = _two_floats(lines[i + 9])
                x2, y2 = _two_floats(lines[i + 10])
                grids.append(
                    dict(
                        fgno=fgno,
                        tstart_max=tstart_max,
                        tend_max=tend_max,
                        dt_check=dt_check,
                        min_level_check=min_level_check,
                        arrival_tol=arrival_tol,
                        interp_method=interp_method,
                        point_style=point_style,
                        nx=nx,
                        ny=ny,
                        x1=x1,
                        y1=y1,
                        x2=x2,
                        y2=y2,
                    )
                )
                i += 11
                continue
            except Exception:
                pass
        i += 1

    return {"kv": kv, "grids": grids}


def parse_fgout_grids_data(text: str) -> Dict[str, Any]:
    lines = [ln.rstrip() for ln in text.splitlines()]
    kv_all = parse_kv_lines(lines)
    kv = keep_only_kv(kv_all, ["num_fgout_grids"])

    grids: List[Dict[str, Any]] = []

    i = 0
    while i < len(lines):
        s = lines[i].split("#", 1)[0].strip()
        if s and re.fullmatch(r"[+-]?\d+", s):
            try:
                fgno = int(s)
                output_style = int(float(_first_number(lines[i + 1])))
                nout = int(float(_first_number(lines[i + 2])))
                tstart = float(_first_number(lines[i + 3]))
                tend = float(_first_number(lines[i + 4]))
                point_style = int(float(_first_number(lines[i + 5])))
                output_format = int(float(_first_number(lines[i + 6])))
                nx, ny = _two_ints(lines[i + 7])
                x1, y1 = _two_floats(lines[i + 8])
                x2, y2 = _two_floats(lines[i + 9])

                qline = lines[i + 10].split("#", 1)[0].strip()
                q_out_vars = [int(t) for t in qline.split() if re.fullmatch(r"\d+", t)]

                grids.append(
                    dict(
                        fgno=fgno,
                        output_style=output_style,
                        nout=nout,
                        tstart=tstart,
                        tend=tend,
                        point_style=point_style,
                        output_format=output_format,
                        nx=nx,
                        ny=ny,
                        x1=x1,
                        y1=y1,
                        x2=x2,
                        y2=y2,
                        q_out_vars=q_out_vars,
                    )
                )
                i += 11
                continue
            except Exception:
                pass
        i += 1

    return {"kv": kv, "grids": grids}


def parse_flagregions_data(text: str) -> Dict[str, Any]:
    lines = [ln.rstrip() for ln in text.splitlines()]

    kv_all = parse_kv_lines(lines)
    kv = keep_only_kv(kv_all, ["num_flagregions"])

    regions: List[Dict[str, Any]] = []

    i = 0
    while i < len(lines):
        s = lines[i].split("#", 1)[0].strip()
        # Match the "name" kv line, e.g.:  'Region_Domain'      =: name
        if "=:" in s and "name" in s:
            try:
                name = parse_kv_lines([s]).get("name")
                minlevel = int(float(_first_number(lines[i + 1])))
                maxlevel = int(float(_first_number(lines[i + 2])))
                t1 = float(_first_number(lines[i + 3]))
                t2 = float(_first_number(lines[i + 4]))
                spatial_region_type = int(float(_first_number(lines[i + 5])))
                sr = lines[i + 6].split("#", 1)[0].strip().split()
                spatial_region = [float(x) for x in sr[:4]]
                regions.append(
                    dict(
                        name=name,
                        minlevel=minlevel,
                        maxlevel=maxlevel,
                        t1=t1,
                        t2=t2,
                        spatial_region_type=spatial_region_type,
                        spatial_region=spatial_region,
                    )
                )
                i += 7
                continue
            except Exception:
                pass
        i += 1

    return {"kv": kv, "regions": regions}


def parse_flowgrades_data(text: str) -> Dict[str, Any]:
    lines = [ln.rstrip() for ln in text.splitlines()]
    kv = parse_kv_lines(lines)

    flowgrades: List[List[Any]] = []
    for ln in lines:
        s = ln.split("#", 1)[0].strip()
        if not s or "=:" in s:
            continue
        toks = s.split()
        if len(toks) == 4:
            nums = []
            ok = True
            for t in toks:
                n = _parse_number(t)
                if n is None:
                    ok = False
                    break
                nums.append(n)
            if ok:
                flowgrades.append(nums)

    return {"kv": kv, "flowgrades": flowgrades}

def parse_gauges_data(text: str) -> Dict[str, Any]:
    """
    Parse gauges.data.

    Expected gauge rows have the form:

        gaugeno x y t1 t2

    The parser finds the ngauges line and reads exactly that many
    gauge records, ignoring later gauge-related settings.
    """
    lines = [ln.rstrip() for ln in text.splitlines()]

    kv_all = parse_kv_lines(lines)
    kv = keep_only_kv(kv_all, ["ngauges"])

    ngauges = int(kv.get("ngauges", 0))
    gauges: List[Dict[str, Any]] = []

    start_index: Optional[int] = None

    for i, line in enumerate(lines):
        code = line.split("#", 1)[0].strip()

        if "=:" not in code:
            continue

        parsed = parse_kv_lines([code])

        if "ngauges" in parsed:
            start_index = i + 1
            break

    if start_index is None:
        if ngauges == 0:
            return {
                "kv": kv,
                "gauges": gauges,
            }

        raise ValueError(
            "gauges.data contains ngauges, but the ngauges line "
            "could not be located"
        )

    for line in lines[start_index:]:
        if len(gauges) >= ngauges:
            break

        code = line.split("#", 1)[0].strip()

        if not code:
            continue

        fields = code.split()

        if len(fields) < 5:
            continue

        try:
            gaugeno = int(fields[0])
            x = float(fields[1])
            y = float(fields[2])
            t1 = float(fields[3])
            t2 = float(fields[4])
        except ValueError:
            continue

        gauges.append(
            {
                "gaugeno": gaugeno,
                "x": x,
                "y": y,
                "t1": t1,
                "t2": t2,
            }
        )

    if len(gauges) != ngauges:
        raise ValueError(
            "Could not parse the expected number of gauges from gauges.data: "
            f"expected {ngauges}, parsed {len(gauges)}"
        )

    return {
        "kv": kv,
        "gauges": gauges,
    }

_SPECIAL_PARSERS = {
    "topo.data": parse_topo_data,
    "qinit_dclaw.data": parse_qinit_dclaw_data,
    "fgmax_grids.data": parse_fgmax_grids_data,
    "fgout_grids.data": parse_fgout_grids_data,
    "flagregions.data": parse_flagregions_data,
    "flowgrades.data": parse_flowgrades_data,
    "gauges.data": parse_gauges_data,
}


def build_fortran_data_block(
    data_dir: Path,
    *,
    include_raw: bool = False,
    normalize_floats: bool = True,
    sanitize_paths: bool = True,
    omit_amr_debug_flags_in_kv: bool = True,
) -> Dict[str, Any]:
    data_dir = Path(data_dir)
    blocks: Dict[str, Any] = {}

    for f in sorted(data_dir.glob("*.data")):
        text = f.read_text()

        if normalize_floats:
            text = normalize_np_float64(text)
        if sanitize_paths:
            text = sanitize_quoted_paths_to_basename(text)

        name = f.name
        if name in _SPECIAL_PARSERS:
            block = _SPECIAL_PARSERS[name](text)
        else:
            kv = parse_kv_lines(text.splitlines())
            if omit_amr_debug_flags_in_kv and name == "amr.data":
                for k in [
                    "dprint",
                    "eprint",
                    "edebug",
                    "gprint",
                    "nprint",
                    "pprint",
                    "rprint",
                    "sprint",
                    "tprint",
                    "uprint",
                ]:
                    kv.pop(k, None)
            block = {"kv": kv}

        if include_raw:
            block["raw"] = text

        blocks[name] = block

    return blocks
