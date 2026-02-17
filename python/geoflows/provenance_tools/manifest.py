from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Keep in sync with config.py (you can later import these from a shared module)
from .versions import (
    MANIFEST_VERSION,
    SCHEMA_VERSION,
    RUN_MANIFEST_SCHEMA_REF,
)


DEFAULT_SCHEMA_REF = "provenance/schemas/run_manifest.schema.json"


def write_run_manifest_json(manifest: Dict[str, Any], out_path: Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2, sort_keys=False) + "\n")
    return out_path


def build_run_manifest_live(
    *,
    manifest_version: str = "1.0.0",
    schema_version: str = "1.0.0",
    schema_ref: str = "provenance/schemas/run_manifest.schema.json",
    generated_tool: str = "geoflows.provenance_tools",
    start_time_local: str,
    elapsed_seconds: float,
    relative_path_from_app_repo_root: str,
    output_dir: str,
    status: str,
    completion_heuristic: str,
    status_line: str,
    repositories: Dict[str, Dict[str, Optional[str]]],
    runtime: Dict[str, str],
    build: Dict[str, Any],
    artifacts: Dict[str, Any],
    # NEW:
    tfinal: Optional[float] = None,
    num_output_times: Optional[int] = None,
    warnings: Optional[List[str]] = None,
) -> Dict[str, Any]:
    return {
        "manifest_version": manifest_version,
        "schema_version": schema_version,
        "schema_ref": schema_ref,
        "generated": {"tool": generated_tool, "mode": "live"},
        "run": {
            "start_time_local": start_time_local,
            "elapsed_seconds": elapsed_seconds,
            "output_dir": output_dir,
            "relative_path_from_app_repo_root": relative_path_from_app_repo_root,
            "status": status,
            "completion_heuristic": completion_heuristic,
            "status_line": status_line,
            # NEW:
            "tfinal": tfinal,
            "num_output_times": num_output_times,
            "warnings": warnings or [],
        },
        "repositories": repositories,
        "runtime": runtime,
        "build": build,
        "artifacts": artifacts,
        "missing_fields": [],
    }



# ---- Retro: from simulation_log_*.txt ----

_RE_KV_LINE = re.compile(r"^\s*([^:]+)\s*:\s*(.*)\s*$")


def build_run_manifest_from_old_log(
    log_path: Path,
    *,
    manifest_version: str = MANIFEST_VERSION,
    schema_version: str = SCHEMA_VERSION,
    schema_ref: str = DEFAULT_SCHEMA_REF,
    generated_tool: str = "geoflows.provenance_tools",
) -> Dict[str, Any]:
    text = Path(log_path).read_text()
    lines = text.splitlines()

    out: Dict[str, Any] = {
        "manifest_version": manifest_version,
        "schema_version": schema_version,
        "schema_ref": schema_ref,
        "generated": {"tool": generated_tool, "mode": "retro"},
        "run": {},
        "repositories": {},
        "runtime": {},
        "build": {},
        "artifacts": {"run_log": str(Path(log_path).name)},
        "missing_fields": [],
    }

    def find_line(prefix: str) -> Optional[str]:
        for ln in lines:
            if ln.strip().startswith(prefix):
                return ln.strip()
        return None

    # Start time
    ln = find_line("Start Time:")
    if ln:
        out["run"]["start_time_local"] = ln.split("Start Time:", 1)[1].strip()
    else:
        out["missing_fields"].append("run.start_time_local")

    # Elapsed
    ln = find_line("Elapsed Time:")
    if ln:
        val = ln.split("Elapsed Time:", 1)[1].strip()
        out["run"]["elapsed_seconds"] = float(val.split()[0])
    else:
        out["missing_fields"].append("run.elapsed_seconds")

    # Relative path (and app repo name)
    for ln in lines:
        if ln.strip().startswith("Relative Path (from"):
            m = re.match(r"Relative Path \(from\s+(.+?)\s+repo root\):\s*(.*)", ln.strip())
            if m:
                out["run"]["application_repo_name"] = m.group(1).strip()
                out["run"]["relative_path_from_app_repo_root"] = m.group(2).strip()
            break

    # Hardware block
    hw: Dict[str, str] = {}
    in_hw = False
    for ln in lines:
        if ln.strip() == "Hardware Info:":
            in_hw = True
            continue
        if in_hw:
            if not ln.strip():
                break
            if ln.strip().startswith("----"):
                continue
            m = _RE_KV_LINE.match(ln)
            if m:
                hw[m.group(1).strip()] = m.group(2).strip()
    out["runtime"].update(hw)

    # Fortran compiler block
    fc = None
    for i, ln in enumerate(lines):
        if ln.strip() == "Fortran Compiler:":
            for j in range(i + 1, min(i + 10, len(lines))):
                s = lines[j].strip()
                if not s or s.startswith("---"):
                    continue
                fc = s
                break
            break
    if fc:
        out["runtime"]["fortran_compiler"] = fc
    else:
        out["missing_fields"].append("runtime.fortran_compiler")

    # Git table
    repo_rows: List[Tuple[str, str, str, str]] = []
    in_git = False
    for ln in lines:
        if ln.strip() == "Git Repositories:":
            in_git = True
            continue
        if in_git:
            if not ln.strip():
                break
            if ln.strip().startswith("Repo") or ln.strip().startswith("---"):
                continue
            toks = ln.split()
            if len(toks) >= 4:
                commit = toks[-1]
                branch = toks[-2]
                url = toks[-3]
                label = " ".join(toks[:-3]).strip()
                repo_rows.append((label, url, branch, commit))

    def key_for_label(label: str) -> str:
        l = label.lower()
        if "application repo" in l:
            return "application"
        if "geoclaw" in l:
            return "geoclaw"
        if "dclaw" in l:
            return "dclaw"
        if "clawpack" in l:
            return "claw"
        return re.sub(r"\W+", "_", l).strip("_")

    for label, url, branch, commit in repo_rows:
        out["repositories"][key_for_label(label)] = {
            "name": label,
            "url": url,
            "branch": branch,
            "commit": commit,
        }

    # Run command
    cmd = None
    for i, ln in enumerate(lines):
        if ln.strip() == "Run Command:":
            for j in range(i + 1, min(i + 10, len(lines))):
                s = lines[j].strip()
                if not s or s.startswith("---"):
                    continue
                cmd = s
                break
            break
    if cmd:
        out["run"]["command"] = cmd

    # Completion heuristic
    ch = None
    for i, ln in enumerate(lines):
        if ln.strip() == "Completion Heuristic:":
            for j in range(i + 1, min(i + 20, len(lines))):
                s = lines[j].strip()
                if not s or s.startswith("---"):
                    continue
                ch = s
                break
            break
    if ch:
        out["run"]["completion_heuristic"] = ch

    # Output dir
    od = None
    for i, ln in enumerate(lines):
        if ln.strip() == "Output Directory:":
            for j in range(i + 1, min(i + 10, len(lines))):
                s = lines[j].strip()
                if not s or s.startswith("---"):
                    continue
                od = s
                break
            break
    if od:
        out["run"]["output_dir"] = od

    # Status line + infer status ("complete"/"failed") if we can
    st = None
    for i, ln in enumerate(lines):
        if ln.strip() == "Status:":
            for j in range(i + 1, min(i + 10, len(lines))):
                s = lines[j].strip()
                if not s or s.startswith("---"):
                    continue
                st = s
                break
            break
    if st:
        out["run"]["status_line"] = st
        s = st.lower()
        if "completed successfully" in s or "heuristic check passed" in s:
            out["run"]["status"] = "complete"
        elif "failed" in s or "error" in s:
            out["run"]["status"] = "failed"

    return out
