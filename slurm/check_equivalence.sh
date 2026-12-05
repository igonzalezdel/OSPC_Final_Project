#!/bin/bash
# AI USE: written with assistance from Claude (Anthropic), reviewed by the author.
#
# Check that the parallel driver matches the sequential run before any timing run.
# This checks correctness only, not speed, so the workers can share fewer cores.
#
# Usage (from the repository root):
#   sbatch slurm/check_equivalence.sh [scenarios] [kernel] [workers...]
#
#   sbatch slurm/check_equivalence.sh                       # 500 scenarios, python, 1 2 4 8 16 32
#   sbatch slurm/check_equivalence.sh 500 numpy             # same with the NumPy kernel
#   sbatch --cpus-per-task=62 slurm/check_equivalence.sh 500 python 64
#
# With the JupyterHub session open (2 CPUs) the per-user limit leaves 62 CPUs.
#SBATCH --job-name=check_equivalence
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=4G
#SBATCH --time=00:30:00
#SBATCH --output=check_equivalence_%j.out

SCENARIOS=${1:-500}
KERNEL=${2:-python}
if [ $# -ge 2 ]; then shift 2; else shift $#; fi
WORKERS=${*:-1 2 4 8 16 32}

type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash
module load SciPy-bundle/2023.11-gfbf-2023b
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

echo "node: $(hostname)   job: $SLURM_JOB_ID   cpus: ${SLURM_CPUS_PER_TASK:-?}   scenarios: $SCENARIOS   kernel: $KERNEL   workers: $WORKERS"
echo "commit: $(git rev-parse --short HEAD 2>/dev/null)"
python scripts/check_equivalence.py --scenarios "$SCENARIOS" --kernel "$KERNEL" --workers $WORKERS
STATUS=$?
echo "exit code: $STATUS"
exit $STATUS
