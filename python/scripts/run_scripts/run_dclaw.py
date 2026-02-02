import os
import re
import subprocess
import datetime
import platform
import time
from pathlib import Path

"""
Run D-Claw simulation and generate log file with repo hashes.

Intended usage from shell (e.g. over SSH):

    nohup python run_dclaw.py > run_driver.log 2>&1 &

Behavior:
- Runs "nice make .output" synchronously.
- Captures stdout+stderr from make into run_YYYY-MM-DD_HH-MM-SS.out
- Heuristically checks completion by comparing:
    * nout, tfinal (from claw.data)
    * fort.tXXXX files in _output
- Renames _output -> _output_YYYY-MM-DD_COMPLETE or _FAILED
- Writes simulation_log_*.txt into the final output directory.
- Moves run_driver.log into the final output directory as
  run_driver_YYYY-MM-DD_HH-MM-SS.log (if it exists).
"""


# ---------------- Git helpers ---------------- #

def get_git_hash(repo_path):
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            text=True,
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        raise RuntimeError(f"Failed to get git hash for repo at {repo_path}")


def get_git_branch(repo_path):
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=repo_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            text=True,
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        raise RuntimeError(f"Failed to get git branch for repo at {repo_path}")


def find_git_root(path):
    path = Path(path).resolve()
    for parent in [path] + list(path.parents):
        if (parent / ".git").exists():
            return parent
    return None


def get_repo_name(repo_path):
    return Path(repo_path).resolve().name


# ---------------- Hardware / compiler info ---------------- #

def get_hardware_info():
    return {
        "System": platform.system(),
        "Node": platform.node(),
        "Release": platform.release(),
        "Version": platform.version(),
        "Machine": platform.machine(),
        "Processor": platform.processor(),
    }


def get_fortran_version():
    fc = os.environ.get("FC")
    if not fc:
        return "Environment variable $FC not set"
    try:
        result = subprocess.run(
            [fc, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        return result.stdout.strip().splitlines()[0]
    except Exception as e:
        return f"Failed to retrieve version: {e}"

def format_git_block(
    rows,
    label_title="Repo",
    url_title="URL",
    branch_title="Branch",
    hash_title="Commit",
):
    """
    rows: list of tuples (label, url, branch, commit_hash)
    Returns a multi-line string with aligned columns.
    """
    if not rows:
        return ""

    label_w = max(len(label_title), *(len(r[0]) for r in rows))
    url_w = max(len(url_title), *(len(r[1]) for r in rows))
    branch_w = max(len(branch_title), *(len(r[2]) for r in rows))

    lines = []

    header = (
        f"{label_title:<{label_w}}  "
        f"{url_title:<{url_w}}  "
        f"{branch_title:<{branch_w}}  "
        f"{hash_title}"
    )
    lines.append(header)

    lines.append(
        f"{'-'*label_w}  "
        f"{'-'*url_w}  "
        f"{'-'*branch_w}  "
        f"{'-'*len(hash_title)}"
    )

    for label, url, branch, h in rows:
        lines.append(
            f"{label:<{label_w}}  "
            f"{url:<{url_w}}  "
            f"{branch:<{branch_w}}  "
            f"{h}"
        )

    return "\n".join(lines)



# ---------------- Completion heuristic helpers ---------------- #

def _first_int(s):
    m = re.search(r'[-+]?\d+', s)
    return int(m.group()) if m else None


def _first_float(s):
    m = re.search(
        r'[-+]?(?:\d+\.?\d*|\d*\.?\d+)(?:[eE][-+]?\d+)?',
        s,
    )
    return float(m.group()) if m else None


def parse_claw_data(path="claw.data"):
    """
    Heuristically parse nout (or num_output_times) and tfinal from claw.data.
    Returns (nout, tfinal), either may be None if not found.
    """
    nout = None
    tfinal = None
    p = Path(path)
    if not p.is_file():
        return None, None

    with p.open() as f:
        for line in f:
            # Strip comments
            s = line.split("#", 1)[0].strip().lower()
            if not s:
                continue

            if "tfinal" in s and tfinal is None:
                tfinal = _first_float(s)
            elif ("nout" in s or "num_output_times" in s) and nout is None:
                nout = _first_int(s)

    return nout, tfinal


def read_time_from_fort_t(path):
    """
    Read the first float from a fort.tXXXX file.
    Assumes the time appears somewhere in the file as a float.
    """
    text = Path(path).read_text()
    return _first_float(text)


def check_simulation_complete(
    output_dir="_output",
    claw_data_path="claw.data",
    rel_tol=1e-6,
):
    """
    Heuristic completion check:

    - Parse nout and tfinal from claw.data
    - Inspect fort.tXXXX files in output_dir
    - Require:
        * max fort.t index >= nout (if nout is known)
        * time in last fort.t matches tfinal within rel_tol

    Returns (is_complete: bool, reason: str).
    """
    outdir = Path(output_dir)
    if not outdir.is_dir():
        return False, f"Output directory {output_dir} not found"

    nout, tfinal = parse_claw_data(claw_data_path)
    if nout is None or tfinal is None:
        return False, "Could not parse nout and/or tfinal from claw.data"

    # Collect fort.tXXXX files and their indices
    fort_ts = []
    for p in outdir.iterdir():
        m = re.match(r"^fort\.t(\d{4})$", p.name)
        if m:
            idx = int(m.group(1))
            fort_ts.append((idx, p))

#    fort_ts = []
#    for p in outdir.glob("fort.t*"):
#        m = re.search(r"(\d{4})$", p.name)
#        if m:
#            idx = int(m.group(1))
#            fort_ts.append((idx, p))

    if not fort_ts:
        return False, "No fort.tXXXX files found in output directory"

    max_idx, last_path = max(fort_ts, key=lambda x: x[0])

    if max_idx < nout:
        return False, f"Last fort.t index {max_idx} < expected nout {nout}"

    t_last = read_time_from_fort_t(last_path)
    if t_last is None:
        return False, f"Could not read time from {last_path.name}"

    # Relative tolerance comparison
    scale = max(1.0, abs(tfinal))
    if abs(t_last - tfinal) > rel_tol * scale:
        return False, f"Last fort.t time {t_last} != tfinal {tfinal}"

    return True, (
        f"Found {last_path.name} (index {max_idx}) "
        f"with time {t_last} matching tfinal {tfinal}"
    )


# ---------------- Main ---------------- #

def main():
    claw_path = os.environ.get("CLAW")
    geoclaw_path = os.environ.get("GEOCLAW")
    dclaw_path = os.environ.get("DCLAW")

    if not (claw_path and geoclaw_path and dclaw_path):
        raise EnvironmentError(
            "CLAW, GEOCLAW, and DCLAW environment variables must be set"
        )

    app_path = Path.cwd()
    app_repo_root = find_git_root(app_path)
    if app_repo_root is None:
        raise RuntimeError("Current working directory is not inside a git repo")
    relative_path = app_path.relative_to(app_repo_root)
    app_repo_name = get_repo_name(app_repo_root)

    now = datetime.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    timestamp_str = now.strftime("%Y-%m-%d_%H-%M-%S")

    # Git info (no dirty/changes reporting)
    app_hash = get_git_hash(app_repo_root)
    claw_hash = get_git_hash(claw_path)
    geoclaw_hash = get_git_hash(geoclaw_path)
    dclaw_hash = get_git_hash(dclaw_path)

    app_branch = get_git_branch(app_repo_root)
    claw_branch = get_git_branch(claw_path)
    geoclaw_branch = get_git_branch(geoclaw_path)
    dclaw_branch = get_git_branch(dclaw_path)

    hardware_info = get_hardware_info()
    fortran_version = get_fortran_version()

    # Run the command (synchronous; nohup handled by outer shell)
    output_dir_name = f"_output_{date_str}"
    run_cmd = ["make", ".output"]
    run_output = f"run_{timestamp_str}.out"

    start_time = time.time()
    with open(run_output, "w") as f:
        process = subprocess.run(
            ["nice"] + run_cmd,
            stdout=f,
            stderr=subprocess.STDOUT,
            text=True,
        )
    elapsed_time = time.time() - start_time

    # Heuristic completion check BEFORE renaming _output
    complete = False
    completion_reason = ""
    try:
        complete, completion_reason = check_simulation_complete(
            output_dir="_output",
            claw_data_path="claw.data",
        )
    except Exception as e:
        completion_reason = f"Completion check raised exception: {e}"

    if process.returncode == 0 and complete:
        status_suffix = "_COMPLETE"
        status_line = (
            "Simulation completed successfully (heuristic check passed). "
            + completion_reason
        )
    elif process.returncode == 0:
        status_suffix = "_FAILED"
        status_line = (
            "Simulation exited with code 0 but completion check failed. "
            + completion_reason
        )
    else:
        status_suffix = "_FAILED"
        status_line = f"Simulation failed with exit code {process.returncode}."

    final_output_dir = f"{output_dir_name}{status_suffix}"
    if Path("_output").exists():
        Path("_output").rename(final_output_dir)

    # Write log
    log_path = Path(f"simulation_log_{timestamp_str}.txt")
    with open(log_path, "w") as log:
        log.write("Simulation Log\n")
        log.write("==============\n\n")
        log.write(f"Start Time: {now.strftime('%Y-%m-%d %H:%M:%S')}\n")
        log.write(f"Elapsed Time: {elapsed_time:.2f} seconds\n\n")
        log.write(
            f"Relative Path (from {app_repo_name} repo root): {relative_path}\n\n"
        )

        log.write("Hardware Info:\n")
        log.write("--------------\n")
        for key, value in hardware_info.items():
            log.write(f"{key}: {value}\n")
        log.write("\n")

        log.write("Fortran Compiler:\n")
        log.write("-----------------\n")
        log.write(f"{fortran_version}\n\n")

        #log.write("Git Repositories:\n")
        #log.write("-----------------\n")
        #log.write(f"Application Repo ({app_repo_name}): {app_branch} @ {app_hash}\n")
        #log.write(f"Clawpack Repo ($CLAW):              {claw_branch} @ {claw_hash}\n")
        #log.write(f"GeoClaw Repo ($GEOCLAW):            {geoclaw_branch} @ {geoclaw_hash}\n")
        #log.write(f"DClaw Repo ($DCLAW):                {dclaw_branch} @ {dclaw_hash}\n\n")

        git_rows = [
            (f"Application Repo ({app_repo_name})", "local", app_branch, app_hash),
            ("Clawpack Repo", "https://github.com/clawpack", claw_branch, claw_hash),
            ("GeoClaw Repo", "https://github.com/clawpack/geoclaw", geoclaw_branch, geoclaw_hash),
            ("DClaw Repo", "https://code.usgs.gov/claw/dclaw", dclaw_branch, dclaw_hash),]

        log.write("Git Repositories:\n")
        log.write("-----------------\n")
        log.write(format_git_block(git_rows) + "\n\n")

        log.write("Run Command:\n")
        log.write("------------\n")
        log.write(f"nice make .output > {run_output} 2>&1\n\n")

        log.write("Completion Heuristic:\n")
        log.write("---------------------\n")
        log.write(completion_reason + "\n\n")

        log.write("Output Directory:\n")
        log.write("-----------------\n")
        log.write(f"{final_output_dir}\n\n")

        log.write("Status:\n")
        log.write("-------\n")
        log.write(f"{status_line}\n")

    print(f"Simulation log written to {log_path}")

    # Move log file and run output into final output directory
    if Path(final_output_dir).exists():
        log_copy_path = Path(final_output_dir) / log_path.name
        log_path.replace(log_copy_path)
        run_output_path = Path(run_output)
        if run_output_path.exists():
            run_output_copy_path = Path(final_output_dir) / run_output_path.name
            run_output_path.replace(run_output_copy_path)
            print(f"Run output copied to {run_output_copy_path}")
        print(f"Log file copied to {log_copy_path}")

        # Move/rename run_driver.log if it exists (created by outer nohup)
        driver_log = Path("run_driver.log")
        if driver_log.exists():
            new_driver_log = Path(final_output_dir) / f"run_driver_{timestamp_str}.log"
            driver_log.replace(new_driver_log)
            print(f"Driver log moved to {new_driver_log}")


if __name__ == "__main__":
    main()
