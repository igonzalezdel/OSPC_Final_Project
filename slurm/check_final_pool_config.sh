#!/bin/bash
# AI USE: written with assistance from Claude (Anthropic), reviewed by the author.
#
# Equivalence check with the exact pool settings of the final paired benchmark
# (slurm/paired_comparison.sh -> scripts/run_benchmark.py): 4 chunks per worker,
# and for 1-32 workers each worker pinned to both logical CPUs of its own
# physical core (--pin-workers); for 64 workers each worker pinned to one
# logical CPU (--pin). Correctness only: small workload, no timing conclusions.
#
# --pin-workers needs one physical core (2 logical CPUs) per worker, so ask for
# 2 x the largest worker count. Set PIN=--pin for the 64-worker run:
#
#   sbatch --nodelist=haskell --cpus-per-task=32 slurm/check_final_pool_config.sh 500 1 2 4 8 16
#   sbatch --nodelist=haskell --cpus-per-task=64 slurm/check_final_pool_config.sh 500 32
#   sbatch --nodelist=haskell --cpus-per-task=64 --export=ALL,PIN=--pin slurm/check_final_pool_config.sh 500 64
#
# 64 CPUs is the whole per-user limit, so the 32-worker job only starts with
# no JupyterHub session open.
#SBATCH --job-name=check_final_pool
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=check_final_pool_%j.out

SCENARIOS=${1:-500}
if [ $# -ge 1 ]; then shift 1; fi
WORKERS=${*:-1 2 4 8 16}
PIN=${PIN:---pin-workers}

type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash
module load SciPy-bundle/2023.11-gfbf-2023b
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

echo "node: $(hostname)   job: $SLURM_JOB_ID   cpus: ${SLURM_CPUS_PER_TASK:-?}   scenarios: $SCENARIOS   workers: $WORKERS"
echo "commit: $(git rev-parse --short HEAD 2>/dev/null)   seed: 42   kernel: python   chunks/worker: 4   pinning: $PIN"
echo "date (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)   node load: $(cut -d' ' -f1 /proc/loadavg)"
python scripts/check_equivalence.py --scenarios "$SCENARIOS" --kernel python \
    --chunks-per-worker 4 $PIN --workers $WORKERS
STATUS=$?
echo "exit code: $STATUS"
exit $STATUS
