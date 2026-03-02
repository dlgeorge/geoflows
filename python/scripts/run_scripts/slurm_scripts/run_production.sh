#!/bin/bash
#SBATCH -A vhp
#SBATCH -N 1
#SBATCH --ntasks-per-node 1
#SBATCH -c 40
#SBATCH -t 10:00:00
#SBATCH --mem=0
#SBATCH -J dclaw40-test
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
echo "Modules:"
module -t list 2>&1 || true
echo "Python:"
which python
python -V

# ---- OpenMP ----
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-1}"
export OMP_DISPLAY_ENV=TRUE
export SLURM_CPU_BIND_VERBOSE=True
export OMP_PROCESS_BIND=True
export OMP_PLACES=cores


# ---- Run ----
srun --cpu-bind=cores --hint=nomultithread python -u run_dclaw.py