#!/bin/bash
# Submit the whole strong-scaling sweep: one Slurm job per worker count,
# plus the sequential reference. All rows go to the same timing CSV.
#
# The cluster nodes (fortran, haskell, julia) are not equally fast, so all
# jobs of one sweep must run on the SAME node. Pass the node as 4th argument.
#
# Usage, from the repository root (not with sbatch, just bash):
#   bash slurm/submit_strong_scaling.sh <scenarios> <reps> [csv] [node]
#   bash slurm/submit_strong_scaling.sh 100000 5 results/timings/strong_scaling_haskell.csv haskell
#   bash slurm/submit_strong_scaling.sh 2000 2 results/timings/test.csv            # quick test, any node
#
# AI USE: written with support from AI assistants (ChatGPT, OpenAI,
# https://chatgpt.com; Claude, Anthropic, https://claude.ai), which guided us
# on the submission loop, the sbatch options and keeping a whole sweep on one
# node. We adapted the script, ran the sweeps on the cluster and checked the
# timing CSVs. Prompts (described; the exact wording was not kept): how to
# submit one Slurm job per worker count, and how to keep a whole sweep on
# one node.

SCENARIOS=${1:?usage: bash slurm/submit_strong_scaling.sh <scenarios> <reps> [csv] [node]}
REPS=${2:?usage: bash slurm/submit_strong_scaling.sh <scenarios> <reps> [csv] [node]}
CSV=${3:-results/timings/strong_scaling.csv}
NODE=${4:-}

NODE_OPTION=()
if [ -n "$NODE" ]; then
    NODE_OPTION=(--nodelist="$NODE")
fi

mkdir -p logs
sbatch "${NODE_OPTION[@]}" --cpus-per-task=2 slurm/benchmark.sh sequential 1 "$SCENARIOS" "$REPS" "$CSV"
for WORKERS in 1 2 4 8 16 32; do
    sbatch "${NODE_OPTION[@]}" --cpus-per-task=$((2 * WORKERS)) slurm/benchmark.sh multiprocessing "$WORKERS" "$SCENARIOS" "$REPS" "$CSV"
done
# AI assistance: ChatGPT (OpenAI, https://chatgpt.com/)
# Prompts included updating the sweep to support 64 workers
# using 64 logical CPUs instead of 128.

# Hyperthreading: 64 workers on 32 physical cores.
sbatch "${NODE_OPTION[@]}" --cpus-per-task=64 slurm/benchmark.sh multiprocessing 64 "$SCENARIOS" "$REPS" "$CSV" python 1

echo "Submitted 8 jobs${NODE:+ on $NODE}. Check with: squeue -u \$USER"
