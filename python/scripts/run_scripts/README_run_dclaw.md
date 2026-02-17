# run_dclaw.py

Run a D-Claw simulation with automated provenance capture.

This script:

- Runs `nice make .output`
- Checks simulation completion
- Renames `_output` to `_output_YYYY-MM-DD_COMPLETE` (or `_FAILED`)
- Writes structured provenance:
  - `provenance/run_config.json`
  - `provenance/run_manifest.json`
  - `provenance/schemas/`
  - `provenance/Makefile.snapshot`
  - `provenance/setrun.py.snapshot`
- Moves logs into the final output directory

---

## Production Run (recommended)

Run in the background using `nohup`:

    nohup python run_dclaw.py > run_driver.log 2>&1 &

This:

- Runs the simulation in the background
- Captures driver output to `run_driver.log`
- Stores Fortran output as `run_YYYY-MM-DD_HH-MM-SS.out`
- Moves logs into the final `_output_*` directory

Monitor progress with:

    tail -f run_driver.log

---

## Interactive Run (development)

Run directly in the simulation directory:

    python run_dclaw.py

This allows you to see progress and errors in real time.

---

## Validate Provenance

After completion:

    python -m geoflows.provenance_tools.validate _output_YYYY-MM-DD_COMPLETE

Expected result:

    OK: provenance/run_config.json validates against ...
    OK: provenance/run_manifest.json validates against ...

---

## Requirements

Before running:

- `CLAW`, `GEOCLAW`, and `DCLAW` environment variables must be set
- Fortran compiler available via `$FC`
- Optional (for validation):

    pip install jsonschema

---

This workflow produces a fully self-contained, reproducible simulation directory suitable for archiving or data release.
