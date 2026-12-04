#!/bin/bash

# Benchmark job: one job = one configuration, repeated REPS times.
# Each run appends one row to the timing CSV.
#
# Usage:
#   sbatch --cpus-per-task=<2 x workers> slurm/benchmark.sh \
#       <implementation> <workers> <scenarios> <reps> [csv] [kernel] [cpus_per_worker]
#
# Kernel: python (default) or numpy.
#
# Examples:
#   sbatch --cpus-per-task=2 slurm/benchmark.sh sequential 1 100000 5
#   sbatch --cpus-per-task=16 slurm/benchmark.sh multiprocessing 8 100000 5
#   sbatch --cpus-per-task=16 slurm/benchmark.sh multiprocessing 8 100000 5 results/timings/numpy.csv numpy
#
# One physical core = 2 Slurm CPUs. 32 workers = 64 CPUs.
#
# cpus_per_worker (default 2) = one physical core per worker. Use 1 only for the
# hyperthreading experiment: one worker per logical CPU, so two workers share
# each physical core. 64 workers on 64 CPUs (32 cores):
#   sbatch --nodelist=haskell --cpus-per-task=64 slurm/benchmark.sh \
#       multiprocessing 64 2000 1 results/timings/ht64_smoke.csv python 1

#SBATCH --job-name=railway_benchmark
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/benchmark_%j.out
#SBATCH --error=logs/benchmark_%j.err

set -euo pipefail

cd "$SLURM_SUBMIT_DIR"

IMPLEMENTATION=${1:?usage: benchmark.sh <sequential|multiprocessing> <workers> <scenarios> <reps> [csv] [kernel]}
WORKERS=${2:?missing workers}
SCENARIOS=${3:?missing scenarios}
REPS=${4:?missing repetitions}
CSV=${5:-results/timings/strong_scaling.csv}
KERNEL=${6:-python}
CPUS_PER_WORKER=${7:-2}

if [[ "$KERNEL" != "python" && "$KERNEL" != "numpy" ]]; then
    echo "ERROR: kernel must be 'python' or 'numpy'" >&2
    exit 2
fi

if [[ "$CPUS_PER_WORKER" != "1" && "$CPUS_PER_WORKER" != "2" ]]; then
    echo "ERROR: cpus_per_worker must be 1 (hyperthreading) or 2 (one core per worker)" >&2
    exit 2
fi

HT_OPTION=()
if [[ "$CPUS_PER_WORKER" == "1" ]]; then
    HT_OPTION=(--allow-hyperthreads)
fi

if [[ "$IMPLEMENTATION" == "sequential" && "$KERNEL" != "python" ]]; then
    echo "ERROR: the sequential implementation only supports the Python kernel" >&2
    exit 2
fi

type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash

module load SciPy-bundle/2023.11-gfbf-2023b

export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1

echo "Job ID: $SLURM_JOB_ID"
echo "Node: $(hostname)"
echo "Allocated CPUs: $SLURM_CPUS_PER_TASK"
echo "Date (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "Node load: $(cut -d ' ' -f 1 /proc/loadavg)"
echo "Git commit: $(git rev-parse HEAD)"
echo "Run: $IMPLEMENTATION, $WORKERS workers, $SCENARIOS scenarios, $REPS repetitions, kernel=$KERNEL, cpus_per_worker=$CPUS_PER_WORKER -> $CSV"

if [ "$SLURM_CPUS_PER_TASK" -lt $((CPUS_PER_WORKER * WORKERS)) ]; then
    echo "ERROR: $WORKERS workers need --cpus-per-task=$((CPUS_PER_WORKER * WORKERS))" >&2
    exit 2
fi

for REP in $(seq 1 "$REPS"); do
    python scripts/run_benchmark.py \
        --implementation "$IMPLEMENTATION" \
        --workers "$WORKERS" \
        --scenarios "$SCENARIOS" \
        --repetition "$REP" \
        --kernel "$KERNEL" \
        ${HT_OPTION[@]+"${HT_OPTION[@]}"} \
        --csv "$CSV"
done

echo "Finished: $REPS rows added to $CSV"
