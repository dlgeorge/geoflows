from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional


def _package_schema_dir() -> Path:
    """
    Return the installed package schema directory:
    geoflows/provenance_tools/schemas/
    """
    return Path(__file__).parent / "schemas"


def copy_schemas(prov_dir: Path) -> Optional[str]:
    """
    Copy packaged schema definitions into:
        <run>/_output_.../provenance/schemas/

    Returns relative path from run root, or None if missing.
    """
    prov_dir = Path(prov_dir)
    src = _package_schema_dir()

    if not (src.exists() and src.is_dir()):
        return None

    dst = prov_dir / "schemas"

    if dst.exists():
        shutil.rmtree(dst)

    shutil.copytree(src, dst)

    # return relative path from run root
    return str(dst.relative_to(prov_dir.parent))
