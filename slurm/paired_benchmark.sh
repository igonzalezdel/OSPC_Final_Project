#!/bin/bash

# AI USE AND REFERENCES
# Written with assistance from ChatGPT (OpenAI, https://chatgpt.com/).
# This script includes AI-generated code.
#
# Prompts included requests to:
# - Coordinate multiprocessing and MPI benchmarks within the same Slurm job.
# - Preserve timing measurements in case of Slurm preemption.
# - Ensure comparable CPU allocations and alternate execution order.
# - Simplify the implementation and improve code readability.

# Compare multiprocessing and MPI on the same node and within the
# same Slurm allocation, reducing differences in experimental conditions.
#
# Both implementations use the same workload, seed, Python kernel
# and number of workers or ranks.
#
# Usage (from the repository root):
# sbatch --nodelist=haskell --ntasks=1 --cpus-per-task=4 \
#     slurm/paired_benchmark.sh 2 2000 1 2
#
# Arguments: workers, scenarios, first repetition, number of repetitions.

#SBATCH --job-name=railway_paired
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/paired_%j.out
#SBATCH --error=logs/paired_%j.err
#SBATCH --open-mode=append

set -euo pipefail

cd "$SLURM_SUBMIT_DIR"

WORKERS=${1:?Missing worker count}
SCENARIOS=${2:?Missing scenario count}
FIRST_REP=${3:?Missing first repetition}
REPS=${4:?Missing repetition count}

# Each physical core has two logical CPUs on our benchmark node.
# Both implementations must receive the same number of physical cores.
TOTAL_CPUS=$((2 * WORKERS))

if [[ "$SLURM_NTASKS" -ne 1 ||
      "$SLURM_CPUS_PER_TASK" -ne "$TOTAL_CPUS" ]]; then
    echo "ERROR: Request 1 task with $TOTAL_CPUS CPUs." >&2
    exit 2
fi

# Load the same software environment used in our other benchmarks.
type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash

module load SciPy-bundle/2023.11-gfbf-2023b
module load mpi4py/3.1.5-gompi-2023b

# Prevent numerical libraries from creating additional threads
# that could compete with our workers or MPI ranks.
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1

# Slurm may restart a job after preemption.
# Save each attempt separately so earlier measurements are preserved
# and repeated runs can be identified during validation.
ATTEMPT=${SLURM_RESTART_COUNT:-0}

PREFIX="results/timings/paired_w${WORKERS}_job${SLURM_JOB_ID}_attempt${ATTEMPT}"
POOL_CSV="${PREFIX}_pool.csv"
MPI_CSV="${PREFIX}_mpi.csv"

mkdir -p results/timings

# Measure the full execution time of both implementations,
# including the Slurm launcher and process startup.
WALL_CSV="${PREFIX}_wall.csv"
echo "implementation,repetition,wall_s" > "$WALL_CSV"

# Record the experimental conditions for reproducibility.
echo "Job ID: $SLURM_JOB_ID"
echo "Restart count: $ATTEMPT"
echo "Node: $(hostname)"
echo "Git commit: $(git rev-parse HEAD)"
echo "Workers or ranks: $WORKERS"
echo "Allocated logical CPUs: $TOTAL_CPUS"
echo "Scenarios: $SCENARIOS"
echo "Seed: 42"

# Multiprocessing uses one parent process with access to the full
# CPU allocation. The parent creates the requested worker processes.
run_pool() {
    echo "Running multiprocessing, repetition $REP"

    /usr/bin/time -a -o "$WALL_CSV" -f "multiprocessing,$REP,%e" \
    srun --ntasks=1 \
        --cpus-per-task="$TOTAL_CPUS" \
        --cpu-bind=verbose,cores \
        python scripts/run_benchmark.py \
        --implementation multiprocessing \
        --workers "$WORKERS" \
        --scenarios "$SCENARIOS" \
        --seed 42 \
        --kernel python \
        --repetition "$REP" \
        --csv "$POOL_CSV"
}

# MPI distributes the work across separate ranks.
# Each rank receives two logical CPUs, corresponding to one physical
# core when the CPU binding is correct.
run_mpi() {
    echo "Running MPI, repetition $REP"

    /usr/bin/time -a -o "$WALL_CSV" -f "mpi,$REP,%e" \
    srun --ntasks="$WORKERS" \
        --cpus-per-task=2 \
        --cpu-bind=verbose,cores \
        python -m src.mpi_simulation \
        --scenarios "$SCENARIOS" \
        --seed 42 \
        --kernel python \
        --repetition "$REP" \
        --timing-csv "$MPI_CSV" \
        --out "results/mpi_runs/paired_job${SLURM_JOB_ID}_attempt${ATTEMPT}_rep${REP}"
}

# Allow repetitions to be divided into smaller batches without
# restarting the repetition numbering at 1 for every submitted job.
LAST_REP=$((FIRST_REP + REPS - 1))

# Alternate the execution order so that neither implementation
# always runs first and potentially benefits from different conditions.
for REP in $(seq "$FIRST_REP" "$LAST_REP"); do
    echo "Starting pair $REP"

    if (( REP % 2 == 1 )); then
        run_pool
        run_mpi
    else
        run_mpi
        run_pool
    fi

    echo "Completed pair $REP"
done

echo "All requested benchmark pairs completed."
echo "Multiprocessing results: $POOL_CSV"
echo "MPI results: $MPI_CSV"

echo "Wall-clock results: $WALL_CSV"