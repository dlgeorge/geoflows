from __future__ import annotations

import os
import time
import datetime
import subprocess
from pathlib import Path

from geoflows.provenance_tools.completion import check_simulation_complete
from geoflows.provenance_tools.git import find_git_root, get_repo_name
from geoflows.provenance_tools.logs import write_simulation_log
from geoflows.provenance_tools.system import get_hardware_info, get_fortran_version
from geoflows.provenance_tools.finalize import finalize_run_provenance
from geoflows.provenance_tools.git import get_git_branch, get_git_hash


def make_run_id_utc() -> str:
    # Filename-safe, sortable, stable across machines
    return datetime.datetime.utcnow().strftime("%Y-%m-%d_UTC-%H%M")


def unique_dir(path: Path) -> Path:
    """
    If 'path' exists, return a new path with _v2, _v3, ... appended.
    """
    path = Path(path)
    if not path.exists():
        return path
    for k in range(2, 1000):
        cand = Path(f"{path}_v{k}")
        if not cand.exists():
            return cand
    raise RuntimeError(f"Could not find a unique directory name near: {path}")


def main():
    claw = os.environ.get("CLAW")
    geoclaw = os.environ.get("GEOCLAW")
    dclaw = os.environ.get("DCLAW")
    if not (claw and geoclaw and dclaw):
        raise EnvironmentError("CLAW, GEOCLAW, and DCLAW environment variables must be set")

    app_dir = Path.cwd()
    app_repo_root = find_git_root(app_dir)
    if app_repo_root is None:
        raise RuntimeError("Current working directory is not inside a git repo")

    relative_path = str(app_dir.relative_to(app_repo_root))
    app_repo_name = get_repo_name(app_repo_root)

    # Local timestamps for human-facing logs
    now_local = datetime.datetime.now()
    timestamp_local = now_local.strftime("%Y-%m-%d_%H-%M-%S")

    # RunId used in directory naming (UTC, includes time)
    run_id = make_run_id_utc()

    run_output = Path(f"run_{timestamp_local}.out")

    start = time.time()
    with run_output.open("w") as f:
        proc = subprocess.run(
            ["nice", "make", ".output"],
            stdout=f,
            stderr=subprocess.STDOUT,
            text=True,
        )
    elapsed = time.time() - start

    complete, reason = check_simulation_complete("_output", "claw.data")
    status = "complete" if proc.returncode == 0 and complete else "failed"

    status_suffix = "_COMPLETE" if status == "complete" else "_FAILED"
    final_output_dir = unique_dir(Path(f"_output_{run_id}{status_suffix}"))

    # Move/rename _output -> final_output_dir if present
    outdir = Path("_output")
    if outdir.exists():
        outdir.rename(final_output_dir)
    else:
        final_output_dir.mkdir(parents=True, exist_ok=True)

    # Move stdout from this driver into final_output_dir
    if run_output.exists():
        run_output.replace(final_output_dir / run_output.name)

    # Move run_driver.log if present (outer nohup)
    driver_log_copy = None
    driver_log = Path("run_driver.log")
    if driver_log.exists():
        new_driver_log = final_output_dir / f"run_driver_{timestamp_local}.log"
        driver_log.replace(new_driver_log)
        driver_log_copy = new_driver_log.name

    # Write simulation_log_*.txt into final output dir
    hardware_info = get_hardware_info()
    fortran_version = get_fortran_version()

    git_rows = [
        (
            f"Application Repo ({app_repo_name})",
            "local",
            get_git_branch(app_repo_root) or "",
            get_git_hash(app_repo_root) or "",
        ),
        (
            "Clawpack Repo",
            "https://github.com/clawpack",
            get_git_branch(Path(claw)) or "",
            get_git_hash(Path(claw)) or "",
        ),
        (
            "GeoClaw Repo",
            "https://github.com/clawpack/geoclaw",
            get_git_branch(Path(geoclaw)) or "",
            get_git_hash(Path(geoclaw)) or "",
        ),
        (
            "DClaw Repo",
            "https://code.usgs.gov/claw/dclaw",
            get_git_branch(Path(dclaw)) or "",
            get_git_hash(Path(dclaw)) or "",
        ),
    ]

    status_line = (
        "Simulation completed successfully (heuristic check passed). " + reason
        if status == "complete"
        else (
            "Simulation exited with code 0 but completion check failed. " + reason
            if proc.returncode == 0
            else f"Simulation failed with exit code {proc.returncode}."
        )
    )

    simlog_path = final_output_dir / f"simulation_log_{timestamp_local}.txt"
    write_simulation_log(
        path=simlog_path,
        start_time_local=now_local.strftime("%Y-%m-%d %H:%M:%S"),
        elapsed_seconds=elapsed,
        app_repo_name=app_repo_name,
        relative_path=relative_path,
        hardware_info=hardware_info,
        fortran_version=fortran_version,
        git_rows=git_rows,
        run_command_line=f"nice make .output > {run_output.name} 2>&1",
        completion_reason=reason,
        output_dir_name=final_output_dir.name,
        status_line=status_line,
    )

    finalize_run_provenance(
        run_dir=final_output_dir,
        app_dir=app_dir,
        app_repo_root=app_repo_root,
        relative_path_from_app_repo_root=relative_path,
        start_time_local=now_local.strftime("%Y-%m-%d %H:%M:%S"),
        elapsed_seconds=elapsed,
        completion_reason=reason,
        status_line=status_line,
        status=status,
        run_output_filename=run_output.name,
        driver_log_filename=driver_log_copy,
        env_paths={"CLAW": claw, "GEOCLAW": geoclaw, "DCLAW": dclaw},
        include_raw_datafiles=False,
    )


if __name__ == "__main__":
    main()
