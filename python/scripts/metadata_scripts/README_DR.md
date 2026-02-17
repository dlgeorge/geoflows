# D-Claw Simulation Data Release  
## [Project Title Placeholder]

U.S. Geological Survey (USGS)  
Cascades Volcano Observatory  

---

## 1. Overview

This data release contains numerical simulation results generated using
the D-Claw debris-flow modeling framework. The simulations represent
[brief description of physical scenario, e.g., landslide-generated debris flows in the Toutle–Cowlitz River system].

All simulation outputs are accompanied by structured, machine-readable
provenance metadata to ensure full reproducibility.

---

## 2. Directory Structure

```
project_root/
├── simulation_A/
│   ├── data/
│   └── provenance/
│
├── simulation_B/
│   ├── data/
│   └── provenance/
│
└── README.md
```

Each simulation directory contains:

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
```

---

## 3. Data Products

The `data/` directory contains processed simulation outputs derived from D-Claw model runs, including:

- Maximum flow depth rasters
- Arrival time rasters
- Time-series outputs
- Multi-band fgmax / fgout products

All rasters are provided in GeoTIFF format.

---

## 4. Provenance and Reproducibility

Each simulation includes a `provenance/` directory containing:

- `run_config.json` – Structured representation of all `.data` configuration files used in the run.
- `run_manifest.json` – Structured metadata describing:
  - Model code versions
  - Git commit hashes
  - Compiler information
  - Hardware environment
  - Build configuration
  - Completion status
- Snapshots of:
  - `Makefile`
  - `setrun.py`
- JSON schema definitions for validation.

For detailed explanation of provenance fields, see:

```
simulation_name/provenance/README_provenance.md
```

---

## 5. Software

Simulations were generated using:

- D-Claw (USGS)
- GeoClaw
- Clawpack

Repository commit hashes are recorded in each simulation’s
`provenance/run_manifest.json`.

---

## 6. Citation

If you use these data, please cite:

[Placeholder for formal citation]

---

## 7. Disclaimer

These data are provided "as is." Although the USGS has processed the data
successfully on a computer system at the U.S. Geological Survey, no warranty
expressed or implied is made regarding the display or utility of the data for
other purposes.

---

## 8. Contact

David L. George  
U.S. Geological Survey  
Cascades Volcano Observatory  

Email: [placeholder]

