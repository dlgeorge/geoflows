from __future__ import annotations

# Bump these when you make backward-incompatible changes to the payload formats
CONFIG_VERSION = "1.0.0"
MANIFEST_VERSION = "1.0.0"

# Bump this when you change the schemas in provenance_tools/schemas/
SCHEMA_VERSION = "1.0.0"

# Default schema refs (relative to run_dir)
RUN_CONFIG_SCHEMA_REF = "provenance/schemas/run_config.schema.json"
RUN_MANIFEST_SCHEMA_REF = "provenance/schemas/run_manifest.schema.json"
