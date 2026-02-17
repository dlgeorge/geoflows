from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from .datafiles import build_fortran_data_block


# Centralized schema version (keeps config + manifest aligned)
from .versions import (
    CONFIG_VERSION,
    SCHEMA_VERSION,
    RUN_CONFIG_SCHEMA_REF,
)

# Always relative to run_dir
DEFAULT_SCHEMA_REF = "provenance/schemas/run_config.schema.json"


def build_run_config(
    data_dir: Path,
    *,
    config_version: str = CONFIG_VERSION,
    schema_version: str = SCHEMA_VERSION,
    schema_ref: str = DEFAULT_SCHEMA_REF,
    include_raw: bool = False,
) -> Dict[str, Any]:
    return {
        "config_version": config_version,
        "schema_version": schema_version,
        "schema_ref": schema_ref,
        "fortran_data": build_fortran_data_block(
            data_dir,
            include_raw=include_raw,
            normalize_floats=True,
            sanitize_paths=True,
        ),
    }


def write_run_config_json(
    run_dir: Path,
    *,
    out_relpath: str = "provenance/run_config.json",
    include_raw: bool = False,
) -> Path:
    run_dir = Path(run_dir)
    out_path = run_dir / out_relpath
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cfg = build_run_config(
        run_dir,
        include_raw=include_raw,
    )

    out_path.write_text(json.dumps(cfg, indent=2, sort_keys=False) + "\n")
    return out_path
