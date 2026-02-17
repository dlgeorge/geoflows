# Computational Provenance Summary

This data release includes automated computational provenance records
for each D-Claw simulation.

Each completed simulation directory contains a `provenance/` folder with:

- `run_config.json` – Structured record of all Fortran `*.data` inputs read by the executable (authoritative configuration).
- `run_manifest.json` – Execution metadata including runtime, completion status, repository commit hashes, hardware, and compiler information.
- `Makefile.snapshot` – Build configuration snapshot.
- `setrun.py.snapshot` – Snapshot of the configuration script that generated input files.
- `schemas/` – JSON schema definitions describing the provenance file structure.

The `run_config.json` reflects the exact parameter values used by the model.
The `run_manifest.json` documents execution context and source code versions.

These files are provided to support transparency and reproducibility.
They are supplementary to the primary data products (e.g., GeoTIFF rasters and time-series files).
