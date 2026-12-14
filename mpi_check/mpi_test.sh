#!/bin/bash
#SBATCH --job-name=mpi_test
#SBATCH --ntasks=2
#SBATCH --cpus-per-task=1
#SBATCH --time=00:02:00
#SBATCH --output=mpi_test_%j.out

# AI USE: written with support from AI assistants (ChatGPT, OpenAI,
# https://chatgpt.com; Claude, Anthropic, https://claude.ai), which guided us
# on the Slurm options, the srun launch and the mpirun fallback. We adapted
# the script, ran it on the cluster (11 Nov 2026, node fortran) and checked
# the output. Prompts (described; the exact wording was not kept): how to
# run an mpi4py script in a Slurm batch job with srun, and what to use if
# srun does not start the processes.

# Submit from this directory:  sbatch mpi_test.sh
source "$SLURM_SUBMIT_DIR/setup_env.sh"
srun python mpi_hello.py
# If srun does not start the MPI processes correctly, use instead:
# mpirun -n 2 python mpi_hello.py
