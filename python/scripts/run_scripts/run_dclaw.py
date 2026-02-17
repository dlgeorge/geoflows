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

    now = datetime.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    timestamp_str = now.strftime("%Y-%m-%d_%H-%M-%S")

    run_output = Path(f"run_{timestamp_str}.out")

    start = time.time()
    with run_output.open("w") as f:
        proc = subprocess.run(["nice", "make", ".output"], stdout=f, stderr=subprocess.STDOUT, text=True)
    elapsed = time.time() - start

    complete, reason = check_simulation_complete("_output", "claw.data")
    status = "complete" if proc.returncode == 0 and complete else "failed"

    status_suffix = "_COMPLETE" if status == "complete" else "_FAILED"
    final_output_dir = Path(f"_output_{date_str}{status_suffix}")

    if Path("_output").exists():
        Path("_output").rename(final_output_dir)

    final_output_dir.mkdir(exist_ok=True)
    run_output.replace(final_output_dir / run_output.name)

    # move run_driver.log if present (outer nohup)
    driver_log_copy = None
    driver_log = Path("run_driver.log")
    if driver_log.exists():
        new_driver_log = final_output_dir / f"run_driver_{timestamp_str}.log"
        driver_log.replace(new_driver_log)
        driver_log_copy = new_driver_log.name

    # write simulation_log_*.txt into final output dir
    hardware_info = get_hardware_info()
    fortran_version = get_fortran_version()

    git_rows = [
        (f"Application Repo ({app_repo_name})", "local", get_git_branch(app_repo_root) or "", get_git_hash(app_repo_root) or ""),
        ("Clawpack Repo", "https://github.com/clawpack", get_git_branch(Path(claw)) or "", get_git_hash(Path(claw)) or ""),
        ("GeoClaw Repo", "https://github.com/clawpack/geoclaw", get_git_branch(Path(geoclaw)) or "", get_git_hash(Path(geoclaw)) or ""),
        ("DClaw Repo", "https://code.usgs.gov/claw/dclaw", get_git_branch(Path(dclaw)) or "", get_git_hash(Path(dclaw)) or ""),
    ]

    status_line = (
        "Simulation completed successfully (heuristic check passed). " + reason
        if status == "complete"
        else ("Simulation exited with code 0 but completion check failed. " + reason if proc.returncode == 0 else f"Simulation failed with exit code {proc.returncode}.")
    )

    simlog_path = final_output_dir / f"simulation_log_{timestamp_str}.txt"
    write_simulation_log(
        path=simlog_path,
        start_time_local=now.strftime("%Y-%m-%d %H:%M:%S"),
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
        start_time_local=now.strftime("%Y-%m-%d %H:%M:%S"),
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
