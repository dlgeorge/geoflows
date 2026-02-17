from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .git import get_repo_info, get_repo_name
from .system import get_hardware_info, get_fortran_version
from .makefile import snapshot_makefile_setrun_and_summarize
from .schemas import copy_schemas
from .config import write_run_config_json
from .manifest import build_run_manifest_live, write_run_manifest_json
from .completion import parse_claw_data


def _compute_run_warnings_from_config(
    run_config: Dict[str, Any],
    *,
    tfinal: Optional[float],
) -> List[str]:
    """
    Produce run-level warnings derived from config + run metadata.
    Keeps config as "truth" and puts interpretation here.
    """
    warnings: List[str] = []
    if tfinal is None:
        return warnings

    fortran = (run_config or {}).get("fortran_data", {})

    def _warn_if_grid_tend_gt_tfinal(
        *,
        file_key: str,
        grids_key: str,
        tend_key: str,
        grid_id_key: str,
        label: str,
    ) -> None:
        block = fortran.get(file_key) or {}
        grids = block.get(grids_key) or []
        for g in grids:
            try:
                tend = float(g.get(tend_key))
            except Exception:
                continue
            if tend > tfinal:
                gid = g.get(grid_id_key, "?")
                warnings.append(
                    f"{label} grid fgno={gid} has {tend_key}={tend} > claw.tfinal={tfinal} "
                    f"(outputs beyond run end will not exist)"
                )

    _warn_if_grid_tend_gt_tfinal(
        file_key="fgout_grids.data",
        grids_key="grids",
        tend_key="tend",
        grid_id_key="fgno",
        label="fgout",
    )

    # fgmax uses tend_max
    _warn_if_grid_tend_gt_tfinal(
        file_key="fgmax_grids.data",
        grids_key="grids",
        tend_key="tend_max",
        grid_id_key="fgno",
        label="fgmax",
    )

    return warnings


def finalize_run_provenance(
    *,
    run_dir: Path,
    app_dir: Path,
    app_repo_root: Path,
    relative_path_from_app_repo_root: str,
    start_time_local: str,
    elapsed_seconds: float,
    completion_reason: str,
    status_line: str,
    status: str,  # "complete" or "failed"
    run_output_filename: str,
    driver_log_filename: Optional[str],
    env_paths: Dict[str, str],  # {"CLAW": "...", "GEOCLAW": "...", "DCLAW": "..."}
    include_raw_datafiles: bool = False,
) -> Dict[str, Any]:
    run_dir = Path(run_dir)
    app_dir = Path(app_dir)
    app_repo_root = Path(app_repo_root)

    prov_dir = run_dir / "provenance"
    prov_dir.mkdir(parents=True, exist_ok=True)

    # snapshots + build summary
    build = snapshot_makefile_setrun_and_summarize(app_dir=app_dir, prov_dir=prov_dir)

    # schemas copy (optional) -- copied from packaged geoflows.provenance_tools/schemas
    schemas_rel = copy_schemas(prov_dir)
    if schemas_rel:
        build["schemas"] = schemas_rel

    # Write config json (parses *.data in run_dir)
    run_config_path = write_run_config_json(run_dir, include_raw=include_raw_datafiles)

    # Parse claw.data for tfinal/nout (prefer run_dir copy)
    nout, tfinal = parse_claw_data(str(run_dir / "claw.data"))
    if nout is None or tfinal is None:
        # fallback: maybe claw.data isn't in run_dir for some reason; try app_dir
        nout2, tfinal2 = parse_claw_data(str(app_dir / "claw.data"))
        nout = nout if nout is not None else nout2
        tfinal = tfinal if tfinal is not None else tfinal2

    # Load config to derive warnings (and potentially other future checks)
    try:
        run_config = json.loads(run_config_path.read_text())
    except Exception:
        run_config = {}

    run_warnings = _compute_run_warnings_from_config(run_config, tfinal=tfinal)

    # repositories
    app_name = get_repo_name(app_repo_root)
    repos: Dict[str, Dict[str, Optional[str]]] = {
        "application": get_repo_info(app_repo_root, name=app_name, url="local"),
    }

    claw = env_paths.get("CLAW")
    geoclaw = env_paths.get("GEOCLAW")
    dclaw = env_paths.get("DCLAW")

    if claw:
        repos["claw"] = get_repo_info(Path(claw), name="Clawpack Repo", url="https://github.com/clawpack")
    if geoclaw:
        repos["geoclaw"] = get_repo_info(Path(geoclaw), name="GeoClaw Repo", url="https://github.com/clawpack/geoclaw")
    if dclaw:
        repos["dclaw"] = get_repo_info(Path(dclaw), name="DClaw Repo", url="https://code.usgs.gov/claw/dclaw")

    # runtime
    runtime = get_hardware_info()
    runtime["fortran_compiler"] = get_fortran_version()

    artifacts = {
        "run_config": str(run_config_path.relative_to(run_dir)),
        "make_stdout": run_output_filename,
        "driver_log": driver_log_filename,
        "makefile_snapshot": build.get("makefile_snapshot"),
        "setrun_snapshot": build.get("setrun_snapshot"),
    }

    manifest = build_run_manifest_live(
        start_time_local=start_time_local,
        elapsed_seconds=elapsed_seconds,
        relative_path_from_app_repo_root=relative_path_from_app_repo_root,
        output_dir=str(run_dir.name),
        status=status,
        completion_heuristic=completion_reason,
        status_line=status_line,
        repositories=repos,
        runtime=runtime,
        build=build,
        artifacts=artifacts,
        # NEW:
        tfinal=tfinal,
        num_output_times=nout,
        warnings=run_warnings,
    )

    manifest_path = run_dir / "provenance" / "run_manifest.json"
    write_run_manifest_json(manifest, manifest_path)

    return manifest
