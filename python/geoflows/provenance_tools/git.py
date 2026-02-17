from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional, Dict


def find_git_root(path: Path) -> Optional[Path]:
    path = Path(path).resolve()
    for parent in [path] + list(path.parents):
        if (parent / ".git").exists():
            return parent
    return None


def get_repo_name(repo_path: Path) -> str:
    return Path(repo_path).resolve().name


def get_git_hash(repo_path: Path) -> Optional[str]:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(Path(repo_path)),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            text=True,
        )
        return result.stdout.strip()
    except Exception:
        return None


def get_git_branch(repo_path: Path) -> Optional[str]:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(Path(repo_path)),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            text=True,
        )
        return result.stdout.strip()
    except Exception:
        return None


def get_repo_info(
    repo_path: Path,
    *,
    name: Optional[str] = None,
    url: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    repo_path = Path(repo_path)
    return {
        "name": name or get_repo_name(repo_path),
        "url": url,
        "branch": get_git_branch(repo_path),
        "commit": get_git_hash(repo_path),
    }
