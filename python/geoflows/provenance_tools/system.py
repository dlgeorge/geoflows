from __future__ import annotations

import os
import platform
import subprocess
from typing import Dict


def get_hardware_info() -> Dict[str, str]:
    return {
        "System": platform.system(),
        "Node": platform.node(),
        "Release": platform.release(),
        "Version": platform.version(),
        "Machine": platform.machine(),
        "Processor": platform.processor(),
    }


def get_fortran_version() -> str:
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
        out = (result.stdout or "").strip().splitlines()
        return out[0] if out else "Unknown Fortran version"
    except Exception as e:
        return f"Failed to retrieve version: {e}"
