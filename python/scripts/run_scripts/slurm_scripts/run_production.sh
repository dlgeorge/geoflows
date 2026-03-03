#!/bin/bash
#SBATCH -A vhp
#SBATCH -N 1
#SBATCH --ntasks=1
#SBATCH -c 40
#SBATCH -t 10:00:00
#SBATCH --mem=0
#SBATCH -J dclaw
#SBATCH -o slurm-%j.out
#SBATCH -e slurm-%j.err

set -euo pipefail

cd "${SLURM_SUBMIT_DIR}"

# ---- Modules ----
#module purge
module load profiles/default
module switch PrgEnv-cray PrgEnv-gnu

# ---- Verify python ----
echo "Host: $(hostname)"
echo "PWD : $(pwd)"
echo "JobID: ${SLURM_JOB_ID}"
echo "CPUs per task: ${SLURM_CPUS_PER_TASK:-}"
echo "PE_ENV=${PE_ENV:-}"
echo "Modules:"
module -t list 2>&1 || true

echo "Compilers:"
echo "  FC=$FC  -> $(command -v "$FC" || true)"
"$FC" --version | head -n 2 || true

echo "Python:"
which python
python -V
python -c "import sys; print(sys.executable)"

# ---- Fresh Build ----
make check
make new

# ---- OpenMP ----
export LFLAGS='-fopenmp'
export OMP_NUM_THREADS=40
export OMP_DISPLAY_ENV=TRUE
export SLURM_CPU_BIND_VERBOSE=True
export OMP_PROCESS_BIND=True
export OMP_PLACES=cores


# ---- Run ----
srun --cpu-bind=cores --hint=nomultithread python -u run_dclaw.py
