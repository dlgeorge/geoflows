#!/bin/bash
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 8
#SBATCH --reservation=dev
#SBATCH -t 00:30:00
#SBATCH -J dclaw-test
#SBATCH -o slurm-%j.out


export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-1}

echo "Running on $(hostname)"
echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
echo "Start time: $(date)"

python run_dclaw.py

echo "End time: $(date)"