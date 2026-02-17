# Computational Provenance Description

## Overview

This data release includes automated computational provenance records
for each D-Claw simulation used to generate the distributed results.

These records document:

- Model configuration parameters
- Numerical input values read by the Fortran executable
- Source code versions of all model repositories
- Build configuration and compiler information
- Runtime system characteristics
- Execution outcome and completion status

The provenance system is designed to support transparency,
reproducibility, and long-term archival traceability.

---

---

## Layout (Data Release Structure)

Each simulation directory in this data release has the following structure:

```
simulation_name/
├── data/
│   ├── ArrivalTimes/
│   ├── MaxDepth/
│   ├── TimeSeries/
│   └── DClaw_Multiband_Output/
│
└── provenance/
    ├── run_config.json
    ├── run_manifest.json
    ├── Makefile.snapshot
    ├── setrun.py.snapshot
    └── schemas/
        ├── run_config.schema.json
        └── run_manifest.schema.json
```

#### Data Directory

The `data/` directory contains the primary and/or post-processed model outputs distributed in this release,
including GeoTIFF rasters and time-series files derived from D-Claw simulations.

#### Provenance Directory

The `provenance/` directory contains structured, machine-readable metadata
documenting the exact model configuration, source code versions, build
environment, and runtime context used to generate the data products.


#### Provenance contents

Each completed simulation directory contains:

```
provenance/
```

The provenance directory includes:

- **run_config.json**  
  Structured record of all Fortran `*.data` files used by the model.
  These values are the exact inputs read by the executable.

- **run_manifest.json**  
  Structured execution metadata including:
  - Simulation start time
  - Elapsed runtime
  - Completion status
  - Repository commit hashes
  - Hardware and compiler information
  - Build configuration summary

- **Makefile.snapshot**  
  Snapshot of the Makefile used to compile the executable.

- **setrun.py.snapshot**  
  Snapshot of the Python configuration script that generated the input files.

- **schemas/**  
  JSON schema definitions describing the structure of the provenance files.

---

## Configuration Authority

The authoritative simulation configuration is contained in the `*.data`
files parsed into `run_config.json`. These files are the inputs directly
read by the D-Claw executable.

Snapshots of `setrun.py` are included for documentation purposes,
but the `*.data` files represent the true model state.

---

## Source Code Versioning

The `run_manifest.json` file records the Git branch and commit hash for:

- Application repository (simulation setup)
- Clawpack
- GeoClaw
- D-Claw

These identifiers allow reconstruction of the exact model source state.

---

## Completion Verification

Each simulation includes an automated completion check verifying:

- Expected output frames were produced
- Final simulation time matches requested `tfinal`

The completion status is recorded in `run_manifest.json`.

---

## Intended Use

The provenance files document model configuration and execution context.
They are supplementary to the primary data products (e.g., GeoTIFF rasters and time-series files)
and enable independent verification and computational reproducibility.
