from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple, Optional


def format_git_block(rows: List[Tuple[str, str, str, str]]) -> str:
    if not rows:
        return ""

    label_w = max(len("Repo"), *(len(r[0]) for r in rows))
    url_w = max(len("URL"), *(len(r[1]) for r in rows))
    branch_w = max(len("Branch"), *(len(r[2]) for r in rows))

    lines = []
    header = f"{'Repo':<{label_w}}  {'URL':<{url_w}}  {'Branch':<{branch_w}}  Commit"
    lines.append(header)
    lines.append(f"{'-'*label_w}  {'-'*url_w}  {'-'*branch_w}  {'-'*6}")

    for label, url, branch, h in rows:
        lines.append(f"{label:<{label_w}}  {url:<{url_w}}  {branch:<{branch_w}}  {h}")

    return "\n".join(lines)


def write_simulation_log(
    *,
    path: Path,
    start_time_local: str,
    elapsed_seconds: float,
    app_repo_name: str,
    relative_path: str,
    hardware_info: Dict[str, str],
    fortran_version: str,
    git_rows: List[Tuple[str, str, str, str]],
    run_command_line: str,
    completion_reason: str,
    output_dir_name: str,
    status_line: str,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w") as log:
        log.write("Simulation Log\n")
        log.write("==============\n\n")
        log.write(f"Start Time: {start_time_local}\n")
        log.write(f"Elapsed Time: {elapsed_seconds:.2f} seconds\n\n")
        log.write(f"Relative Path (from {app_repo_name} repo root): {relative_path}\n\n")

        log.write("Hardware Info:\n")
        log.write("--------------\n")
        for k, v in hardware_info.items():
            log.write(f"{k}: {v}\n")
        log.write("\n")

        log.write("Fortran Compiler:\n")
        log.write("-----------------\n")
        log.write(f"{fortran_version}\n\n")

        log.write("Git Repositories:\n")
        log.write("-----------------\n")
        log.write(format_git_block(git_rows) + "\n\n")

        log.write("Run Command:\n")
        log.write("------------\n")
        log.write(run_command_line + "\n\n")

        log.write("Completion Heuristic:\n")
        log.write("---------------------\n")
        log.write(completion_reason + "\n\n")

        log.write("Output Directory:\n")
        log.write("-----------------\n")
        log.write(f"{output_dir_name}\n\n")

        log.write("Status:\n")
        log.write("-------\n")
        log.write(f"{status_line}\n")

    return path
