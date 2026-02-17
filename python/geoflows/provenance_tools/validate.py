from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

# jsonschema is the standard library for this; keep it optional but explicit.
try:
    import jsonschema
    from jsonschema.validators import validator_for
except Exception as e:  # pragma: no cover
    jsonschema = None
    validator_for = None
    _JSONSCHEMA_IMPORT_ERROR = e
else:
    _JSONSCHEMA_IMPORT_ERROR = None

from .versions import (
    RUN_CONFIG_SCHEMA_REF,
    RUN_MANIFEST_SCHEMA_REF,
)


class SchemaNotFoundError(FileNotFoundError):
    pass


class ValidationToolMissingError(RuntimeError):
    pass


@dataclass
class ValidationResult:
    ok: bool
    document_path: Path
    schema_path: Path
    errors: Sequence[str]


def _require_jsonschema() -> None:
    if jsonschema is None or validator_for is None:
        raise ValidationToolMissingError(
            "jsonschema is required for validation but is not importable. "
            "Install it in your environment, e.g. `python -m pip install jsonschema` "
            f"(import error: {_JSONSCHEMA_IMPORT_ERROR})"
        )


def _read_json(path: Path) -> Dict[str, Any]:
    path = Path(path)
    return json.loads(path.read_text())


def _resolve_schema_path(run_dir: Path, schema_ref: str) -> Path:
    """
    schema_ref is expected to be relative to run_dir (e.g. 'provenance/schemas/...').
    """
    run_dir = Path(run_dir)
    schema_path = (run_dir / schema_ref).resolve()
    if not schema_path.exists():
        raise SchemaNotFoundError(f"Schema not found: {schema_path} (from schema_ref='{schema_ref}')")
    return schema_path


def _collect_local_ref_schemas(schema_root: Path) -> Dict[str, Any]:
    """
    Build a simple in-memory store mapping filenames to their schemas.

    This is mainly useful if you later add $ref between schema files in the same folder.
    For now your schemas are single-file, but this makes the validator more robust.
    """
    schema_root = Path(schema_root)
    store: Dict[str, Any] = {}
    if not schema_root.exists():
        return store

    for p in schema_root.glob("*.json"):
        try:
            store[p.name] = _read_json(p)
        except Exception:
            # Ignore unreadable schema files; validator will fail later if needed.
            pass
    return store


def _make_resolver(schema_path: Path) -> Optional["jsonschema.RefResolver"]:
    """
    Create a resolver rooted at the local schema directory so that local $ref can work.

    Note: jsonschema's resolver APIs have evolved; this keeps it simple/compatible.
    """
    if jsonschema is None:  # pragma: no cover
        return None

    schema_root = schema_path.parent
    store = _collect_local_ref_schemas(schema_root)

    base_uri = schema_root.as_uri() + "/"  # ensures relative refs resolve
    # jsonschema.RefResolver is deprecated in newer versions but still widely available.
    try:
        resolver = jsonschema.RefResolver(base_uri=base_uri, referrer={}, store=store)  # type: ignore[attr-defined]
    except Exception:
        resolver = None
    return resolver


def validate_document_against_schema(
    *,
    document: Dict[str, Any],
    document_path: Path,
    schema: Dict[str, Any],
    schema_path: Path,
) -> ValidationResult:
    _require_jsonschema()

    # Choose appropriate validator class based on schema's declared dialect, if possible
    ValidatorCls = validator_for(schema)
    ValidatorCls.check_schema(schema)

    resolver = _make_resolver(schema_path)

    v = ValidatorCls(schema, resolver=resolver)
    errors = sorted(v.iter_errors(document), key=lambda e: list(e.absolute_path))

    msgs = []
    for e in errors:
        loc = "$"
        if e.absolute_path:
            loc += "".join(f"[{repr(p)}]" if isinstance(p, int) else f".{p}" for p in e.absolute_path)
        msgs.append(f"{loc}: {e.message}")

    return ValidationResult(
        ok=(len(msgs) == 0),
        document_path=Path(document_path),
        schema_path=Path(schema_path),
        errors=msgs,
    )


def validate_json_file(
    *,
    run_dir: Path,
    json_relpath: str,
    schema_ref_fallback: str,
) -> ValidationResult:
    """
    Validate a run artifact JSON file against the schema indicated by its 'schema_ref'
    field (preferred), or schema_ref_fallback if missing.
    """
    run_dir = Path(run_dir)
    doc_path = run_dir / json_relpath
    if not doc_path.exists():
        raise FileNotFoundError(f"Document not found: {doc_path}")

    doc = _read_json(doc_path)

    schema_ref = doc.get("schema_ref") or schema_ref_fallback
    schema_path = _resolve_schema_path(run_dir, schema_ref)
    schema = _read_json(schema_path)

    return validate_document_against_schema(
        document=doc,
        document_path=doc_path,
        schema=schema,
        schema_path=schema_path,
    )


def validate_run_config(run_dir: Path, *, relpath: str = "provenance/run_config.json") -> ValidationResult:
    return validate_json_file(
        run_dir=run_dir,
        json_relpath=relpath,
        schema_ref_fallback=RUN_CONFIG_SCHEMA_REF,
    )


def validate_run_manifest(run_dir: Path, *, relpath: str = "provenance/run_manifest.json") -> ValidationResult:
    return validate_json_file(
        run_dir=run_dir,
        json_relpath=relpath,
        schema_ref_fallback=RUN_MANIFEST_SCHEMA_REF,
    )


def validate_run_dir(
    run_dir: Path,
    *,
    validate_config: bool = True,
    validate_manifest: bool = True,
) -> Tuple[ValidationResult, Optional[ValidationResult]]:
    """
    Convenience: validate both config and manifest.

    Returns (config_result, manifest_result_or_None).
    """
    cfg_res: Optional[ValidationResult] = None
    man_res: Optional[ValidationResult] = None

    if validate_config:
        cfg_res = validate_run_config(run_dir)
    if validate_manifest:
        man_res = validate_run_manifest(run_dir)

    assert cfg_res is not None
    return cfg_res, man_res


def _print_result(res: ValidationResult) -> int:
    if res.ok:
        print(f"OK: {res.document_path} validates against {res.schema_path}")
        return 0
    print(f"FAIL: {res.document_path} does not validate against {res.schema_path}")
    for msg in res.errors:
        print(f"  - {msg}")
    return 2


def main(argv: Optional[Sequence[str]] = None) -> int:
    """
    Simple CLI usage:
        python -m geoflows.provenance_tools.validate /path/to/_output_YYYY-MM-DD_COMPLETE

    Validates:
      - provenance/run_config.json
      - provenance/run_manifest.json
    """
    import argparse

    p = argparse.ArgumentParser(description="Validate geoflows provenance JSON against local schemas")
    p.add_argument("run_dir", type=str, help="Run directory (e.g., _output_YYYY-MM-DD_COMPLETE)")
    p.add_argument("--no-config", action="store_true", help="Skip run_config validation")
    p.add_argument("--no-manifest", action="store_true", help="Skip run_manifest validation")
    args = p.parse_args(list(argv) if argv is not None else None)

    run_dir = Path(args.run_dir)

    rc = 0
    if not args.no_config:
        rc = max(rc, _print_result(validate_run_config(run_dir)))
    if not args.no_manifest:
        rc = max(rc, _print_result(validate_run_manifest(run_dir)))

    return rc


if __name__ == "__main__":
    raise SystemExit(main())
