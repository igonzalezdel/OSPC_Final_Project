#!/bin/bash
# AI USE: written with assistance from Claude (Anthropic), reviewed by the author.
#
# Experiment E: chunk size, worker utilization and CPU affinity.
# One job = one worker count. Inside the job every combination of
# chunks per worker (1 4 16 64) x pinned/unpinned runs REPS times,
# so all configurations share the same allocation and node.
#
# Ask for 2 CPUs per worker (one physical core each) and pin the node:
#   sbatch --nodelist=haskell --cpus-per-task=16 slurm/chunk_experiment.sh 8  100000 5
#   sbatch --nodelist=haskell --cpus-per-task=32 slurm/chunk_experiment.sh 16 100000 5
#   sbatch --nodelist=haskell --cpus-per-task=64 slurm/chunk_experiment.sh 32 100000 5
# Pilot first (about a minute):
#   sbatch --nodelist=haskell --cpus-per-task=8 slurm/chunk_experiment.sh 4 2000 1 results/chunk_pilot
#
# 64 CPUs is the per-user maximum: close the JupyterHub session (it holds 2)
# before the 32-worker job can start. The job keeps running without it.
#SBATCH --job-name=chunk_experiment
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/chunk_experiment_%j.out

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"

WORKERS=${1:?usage: chunk_experiment.sh <workers> <scenarios> <reps> [out_dir]}
SCENARIOS=${2:?missing scenarios}
REPS=${3:?missing repetitions}
OUT=${4:-results/chunk_experiment}

if [ "$SLURM_CPUS_PER_TASK" -lt $((2 * WORKERS)) ]; then
    echo "ERROR: $WORKERS workers need --cpus-per-task=$((2 * WORKERS))" >&2
    exit 2
fi

type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash
module load SciPy-bundle/2023.11-gfbf-2023b
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1

echo "Job $SLURM_JOB_ID on $(hostname), $SLURM_CPUS_PER_TASK CPUs, commit $(git rev-parse --short HEAD)"
echo "Date (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ), node load $(cut -d ' ' -f 1 /proc/loadavg)"

python scripts/run_chunk_experiment.py --workers "$WORKERS" --scenarios "$SCENARIOS" \
    --reps "$REPS" --out "$OUT"

echo "Finished: results in $OUT/runs.csv and $OUT/chunks.csv"
