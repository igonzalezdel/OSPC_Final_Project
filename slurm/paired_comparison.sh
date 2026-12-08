#!/bin/bash
#
# Matched MPI vs multiprocessing benchmark.
#
# Usage:
#   sbatch --nodelist=haskell \
#     --cpus-per-task=<2 x workers, or 64 for 64 workers> \
#     slurm/paired_comparison.sh <workers> [scenarios] [reps]
#
# AI USE AND REFERENCES
# Developed with assistance from ChatGPT (OpenAI). The author reviewed,
# adapted, and tested the script.

#SBATCH --job-name=railway_paired
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=logs/paired_%j.out
#SBATCH --error=logs/paired_%j.err

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"

WORKERS=${1:?usage: paired_comparison.sh <workers> [scenarios] [reps]}
SCENARIOS=${2:-110000}
REPS=${3:-5}

if [[ ! "$WORKERS" =~ ^(1|2|4|8|16|32|64)$ ]]; then
    echo "ERROR: workers must be 1, 2, 4, 8, 16, 32 or 64" >&2
    exit 2
fi

# 64 workers use one logical CPU each (64 CPUs = 32 physical cores, SMT),
# so the job stays within the 64-CPU per-user limit.
if [[ "$WORKERS" -eq 64 ]]; then
    EXPECTED_CPUS=64
else
    EXPECTED_CPUS=$((2 * WORKERS))
fi
if [[ "$SLURM_CPUS_PER_TASK" -ne "$EXPECTED_CPUS" ]]; then
    echo "ERROR: expected $EXPECTED_CPUS allocated CPUs, got $SLURM_CPUS_PER_TASK" >&2
    exit 2
fi

if [[ "$SLURM_NTASKS" -ne 1 ]]; then
    echo "ERROR: expected one orchestrator task, got $SLURM_NTASKS" >&2
    exit 2
fi

type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash

module load SciPy-bundle/2023.11-gfbf-2023b
module load mpi4py/3.1.5-gompi-2023b

export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1

mkdir -p logs results/timings results/paired_runs

echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "Allocated tasks: $SLURM_NTASKS"
echo "Allocated CPUs per task: $SLURM_CPUS_PER_TASK"
echo "Workers/ranks: $WORKERS"
echo "Scenarios: $SCENARIOS"
echo "Repetitions: $REPS"
echo "Date (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "Node load: $(cut -d ' ' -f 1 /proc/loadavg)"
echo "Git commit: $(git rev-parse HEAD)"

python scripts/run_paired_comparison.py \
    --workers "$WORKERS" \
    --scenarios "$SCENARIOS" \
    --reps "$REPS" \
    --seed 42 \
    --data data/madrid_cercanias \
    --kernel python

echo "Paired comparison job completed."
