#!/bin/bash
#SBATCH -A vhp
#SBATCH -p workq
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 40
#SBATCH -t 00:10:00
#SBATCH -J dclaw40-test
#SBATCH -o slurm-%j.out
#SBATCH -e slurm-%j.err

set -euo pipefail

echo "Job started: $(date)"
echo "Job ID: ${SLURM_JOB_ID}"
echo "Partition: ${SLURM_JOB_PARTITION}"
echo "Node(s): ${SLURM_JOB_NODELIST}"
echo "Running on: $(hostname)"
echo "CPUs per task: ${SLURM_CPUS_PER_TASK}"

# Clean if needed
module purge
module load profiles/denali

# If your profile does not auto-activate conda in non-interactive shells
conda_activate_default || true

# OpenMP settings
export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-1}
export OMP_PLACES=cores
export OMP_PROC_BIND=close

# verification
#export OMP_DISPLAY_ENV=TRUE

# does it automatically run from the directory where you submitted the job
cd "${SLURM_SUBMIT_DIR}"

# Run 
python run_dclaw.py

echo "Job finished: $(date)"