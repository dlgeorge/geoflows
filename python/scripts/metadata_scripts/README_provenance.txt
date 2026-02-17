COMPUTATIONAL PROVENANCE DESCRIPTION
====================================

Overview
--------

This data release includes automated computational provenance records
for each D-Claw simulation used to generate the distributed results.

The purpose of these records is to document:

  • The exact model configuration used
  • The numerical parameter values supplied to the Fortran executable
  • The source code versions of all model repositories
  • The build environment and compiler information
  • The runtime system characteristics
  • The execution outcome and completion status

These records are designed to support transparency, reproducibility,
and long-term archival traceability.


Directory Structure
--------------------

Each completed simulation directory contains a subdirectory:

    provenance/

The provenance directory contains the following files:

  run_config.json
      Structured record of all Fortran *.data files used by the model.
      These values are the exact inputs read by the D-Claw executable.

  run_manifest.json
      Structured record of execution metadata, including:
          - Simulation start time
          - Elapsed runtime
          - Completion status
          - Repository commit hashes
          - Hardware and compiler information
          - Build configuration summary

  Makefile.snapshot
      Snapshot of the Makefile used to compile the executable.

  setrun.py.snapshot
      Snapshot of the Python configuration script that generated
      the *.data files.

  schemas/
      JSON schema definitions describing the structure of the
      run_config.json and run_manifest.json files.


Configuration Authority
------------------------

The authoritative configuration for each simulation is contained
in the *.data files parsed into run_config.json. These files are
the inputs directly read by the Fortran executable.

Snapshots of setrun.py are provided for documentation purposes,
but the *.data files represent the actual model state.


Source Code Versioning
----------------------

The run_manifest.json file records the Git branch and commit hash
for the following repositories at runtime:

  • Application repository (simulation setup)
  • Clawpack
  • GeoClaw
  • D-Claw

These identifiers allow the exact model source state to be reconstructed.


Validation and Completion
--------------------------

Each simulation includes an automated completion check that verifies:

  • The expected number of output frames were produced
  • The final simulation time matches the requested tfinal

The completion status is recorded in run_manifest.json.


Intended Use
------------

These provenance files are provided to document model configuration
and execution context. They are supplementary to the primary data
products (e.g., GeoTIFF rasters, time-series files).

They are not required for standard data use, but they enable
independent verification and computational reproducibility.
