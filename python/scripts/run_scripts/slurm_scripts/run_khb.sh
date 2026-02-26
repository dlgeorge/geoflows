#!/bin/bash
#SBATCH -A lhp
#SBATCH -N 1
#SBATCH -c 40
#SBATCH --ntasks-per-node 1 # this is redundant, but it doesn't hurt be explicit
#SBATCH -t 2:00:00
#SBATCH --mem-per-cpu 4G
#SBATCH --array=1-385%60
###SBATCH --array=1-385%50

#SBATCH --job-name=2m


# Set environment
module switch PrgEnv-cray PrgEnv-gnu
source activate core2
source set_env.sh

# set compiler flags
export FFLAGS='-O2 -fopenmp -std=legacy'
export LFLAGS='-fopenmp'
export OMP_NUM_THREADS=40
export FC="ftn"
export SLURM_CPU_BIND_VERBOSE=True
export OMP_PROCESS_BIND=True
export OMP_PLACES=threads
 