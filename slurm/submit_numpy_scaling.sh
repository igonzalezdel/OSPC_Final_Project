#!/bin/bash

# Submit the NumPy multiprocessing strong-scaling sweep.
# One Slurm job per worker count; no sequential job is repeated.
#
# AI USE: I wrote this script with support from ChatGPT (OpenAI,
# https://chatgpt.com), which helped with the submission loop and the
# sbatch options. I reviewed and adapted it, and ran it on the cluster.
#
# Usage:
#   bash slurm/submit_numpy_scaling.sh <scenarios> <reps> [csv] [node]
#
# Example:
#   bash slurm/submit_numpy_scaling.sh 100000 5 results/timings/numpy_scaling_haskell.csv haskell
#   bash slurm/submit_numpy_scaling.sh 2000 2 results/timings/numpy_test.csv haskell

SCENARIOS=${1:?usage: bash slurm/submit_numpy_scaling.sh <scenarios> <reps> [csv] [node]}
REPS=${2:?missing repetitions}
CSV=${3:-results/timings/numpy_scaling.csv}
NODE=${4:-}

NODE_OPTION=()
if [[ -n "$NODE" ]]; then
    NODE_OPTION=(--nodelist="$NODE")
fi

mkdir -p logs

for WORKERS in 1 2 4 8 16 32; do
    sbatch "${NODE_OPTION[@]}" \
        --cpus-per-task=$((2 * WORKERS)) \
        slurm/benchmark.sh multiprocessing "$WORKERS" \
        "$SCENARIOS" "$REPS" "$CSV" numpy
done

echo "Submitted 6 NumPy multiprocessing jobs${NODE:+ on $NODE}."
echo "Timing CSV: $CSV"
echo "Check queue with: squeue -u \$USER"
