from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .git import get_repo_info, get_repo_name
from .system import get_hardware_info, get_fortran_version
from .makefile import snapshot_makefile_setrun_and_summarize
from .schemas import copy_schemas
from .config import write_run_config_json
from .manifest import build_run_manifest_live, write_run_manifest_json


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

    # schemas copy (optional) -- now copied from packaged geoflows.provenance_tools/schemas
    schemas_rel = copy_schemas(prov_dir)
    if schemas_rel:
        build["schemas"] = schemas_rel

    # write config json (parses *.data in run_dir)
    run_config_path = write_run_config_json(run_dir, include_raw=include_raw_datafiles)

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
    )

    manifest_path = run_dir / "provenance" / "run_manifest.json"
    write_run_manifest_json(manifest, manifest_path)

    return manifest
