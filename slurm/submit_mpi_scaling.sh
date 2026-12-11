#!/bin/bash
# AI USE AND REFERENCES
#
# This script was developed with assistance from Claude (Anthropic). It follows
# the structure of slurm/submit_numpy_scaling.sh and submits one MPI job per
# number of ranks.
#

# Submit the MPI strong-scaling sweep: one Slurm job per number of ranks.
# All configurations can be pinned to the same node for fair comparison.
#
# Usage:
#   bash slurm/submit_mpi_scaling.sh <scenarios> <reps> [csv] [node]
#
# Examples:
#   bash slurm/submit_mpi_scaling.sh 100000 5
#   bash slurm/submit_mpi_scaling.sh 100000 5 results/timings/mpi_scaling.csv haskell
#   bash slurm/submit_mpi_scaling.sh 2000 2 results/timings/mpi_test.csv haskell

SCENARIOS=${1:?usage: bash slurm/submit_mpi_scaling.sh <scenarios> <reps> [csv] [node]}
REPS=${2:?usage: bash slurm/submit_mpi_scaling.sh <scenarios> <reps> [csv] [node]}
CSV=${3:-results/timings/mpi_scaling.csv}
NODE=${4:-}

mkdir -p logs

NODE_OPTION=()
if [[ -n "$NODE" ]]; then
    NODE_OPTION=(--nodelist="$NODE")
fi

for RANKS in 1 2 4 8 16 32; do
    sbatch "${NODE_OPTION[@]}" \
        --ntasks="$RANKS" \
        --cpus-per-task=2 \
        slurm/mpi_run.sh "$RANKS" "$SCENARIOS" "$REPS" "$CSV"
done

echo "Submitted 6 MPI jobs."
if [[ -n "$NODE" ]]; then
    echo "Requested node: $NODE"
fi
echo "Check queue with: squeue -u \$USER"
