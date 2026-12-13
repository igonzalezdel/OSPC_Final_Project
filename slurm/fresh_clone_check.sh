#!/bin/bash
# AI USE AND REFERENCES
#
# This script was developed with assistance from Claude (Anthropic). It follows
# the environment setup of slurm/mpi_run.sh and the small run of README Section 5.
#
# Fresh-clone check: clones the repository into an empty temporary folder, runs
# the small README configuration (5 scenarios, seed 42) with the sequential,
# multiprocessing, MPI (2 ranks) and NumPy-kernel versions, and checks that the
# four outputs are identical. It then rebuilds the archived tables and runs the
# tests. Nothing is written inside the working copy you submit from.
#
# Submit from any folder (logs/ must exist: mkdir -p logs):
#   sbatch slurm/fresh_clone_check.sh [branch]
# The default branch is main. The result is in logs/fresh_clone_<jobid>.out.
#SBATCH --job-name=fresh_clone
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=2
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:25:00
#SBATCH --output=logs/fresh_clone_%j.out
#SBATCH --error=logs/fresh_clone_%j.err

set -uo pipefail
BRANCH=${1:-main}
URL=https://github.com/igonzalezdel/OSPC_Final_Project.git
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
START=$(date +%s)
FAIL=0
step() { echo; echo "== $*"; }
check() { if "$@"; then echo "OK:   $*"; else echo "FAIL: $*"; FAIL=1; fi; }

step "Clone $URL ($BRANCH) into a temporary folder"
check git clone --quiet --branch "$BRANCH" "$URL" "$WORK/repo"
cd "$WORK/repo" || exit 1
echo "Commit: $(git rev-parse --short HEAD)"

step "Load the modules (README Section 4 and slurm/mpi_run.sh)"
type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash
module load SciPy-bundle/2023.11-gfbf-2023b
module load mpi4py/3.1.5-gompi-2023b
# Plot scripts need matplotlib (not part of SciPy-bundle). Check the exact name
# with: module avail matplotlib
module load matplotlib/3.8.2-gfbf-2023b 2>/dev/null || echo "NOTE: matplotlib module not loaded"
check python -c "import matplotlib, pandas"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python --version

step "Sequential, 5 scenarios, seed 42 (README Section 5, step 1)"
check python -m src.simulation --scenarios 5 --seed 42 --out results/fc_seq

step "Multiprocessing, 2 workers (README Section 5, step 2)"
check python -m src.parallel --workers 2 --scenarios 5 --seed 42 --kernel python --out results/fc_par

step "MPI, 2 ranks (docs/README_mpi.md)"
check srun -n 2 --cpus-per-task=2 python -m src.mpi_simulation --scenarios 5 --seed 42 --out results/fc_mpi

step "NumPy kernel, 2 workers (docs/numpy_scaling.md)"
check python -m src.parallel --workers 2 --scenarios 5 --seed 42 --kernel numpy --out results/fc_numpy

step "Compare the four outputs"
check diff -q results/fc_seq/scenarios.csv results/fc_par/scenarios.csv
check diff -q results/fc_seq/scenarios.csv results/fc_mpi/scenarios.csv
check diff -q results/fc_seq/scenarios.csv results/fc_numpy/scenarios.csv

step "Rebuild the final tables and figures from the archived CSVs"
mkdir -p results/fc_plots
check python scripts/plot_scaling.py docs/timings/strong_scaling_haskell.csv --scenarios 100000 --kernel python --baseline multiprocessing
check python scripts/plot_weak_scaling.py docs/timings/weak_scaling_haskell.csv --out-dir results/fc_plots/weak
check python scripts/analyze_chunk_experiment.py --runs docs/timings/chunk_experiment/runs.csv --out results/fc_plots/chunk --plots results/fc_plots/chunk
check python scripts/estimate_serial_fraction.py
if [ -d docs/timings/paired_raw ]; then
    check python scripts/analyze_paired_comparison.py docs/timings/paired_raw
fi
# Delete the archived figures first, so that the checks below only pass if the
# scripts really rebuild them.
rm -f docs/plots/paired_compute_speedup.png docs/plots/paired_compute_efficiency.png docs/plots/paired_external_wall_time.png
check python scripts/plot_paired_comparison.py
check test -s docs/plots/paired_compute_speedup.png
check test -s docs/plots/paired_compute_efficiency.png
check test -s docs/plots/paired_external_wall_time.png
# The rebuilt tables must equal the committed ones (the PNG files may differ
# slightly between matplotlib versions, so they are not compared byte by byte).
check git diff --quiet -- docs/timings/paired_campaign_summary.csv docs/timings/paired_campaign_repetitions.csv

step "Amdahl, Karp-Flatt and overhead analysis (docs/amdahl_analysis.md)"
check python scripts/analyze_amdahl.py
check git diff --quiet -- docs/timings/amdahl_summary.csv docs/timings/amdahl_fits.csv docs/timings/amdahl_crosscheck.csv docs/timings/amdahl_numpy_weak.csv
check test -s docs/plots/amdahl_speedup_fit.png
check test -s docs/plots/amdahl_overhead.png
check test -s docs/plots/amdahl_karp_flatt.png

step "Weak scaling with pinned workers (docs/weak_scaling.md, Section 7)"
check python scripts/plot_weak_scaling.py docs/timings/weak_scaling_pinned_haskell.csv --out-dir results/fc_plots/weak_pinned
check diff -q results/fc_plots/weak_pinned/weak_scaling_elapsed_s.csv docs/plots/weak_pinned/weak_scaling_elapsed_s.csv

step "Connection ranking, 110,000 scenarios (docs/link_criticality.md, about 1-2 minutes)"
check python scripts/link_criticality.py --scenarios 110000 --out results/fc_links
check diff -q results/fc_links/link_criticality.csv docs/link_criticality/link_criticality.csv

step "Unit tests"
check python -m unittest tests.test_sequential tests.test_scenarios tests.test_simulation tests.test_parallel tests.test_correctness tests.test_madrid_dataset tests.test_mpi_simulation

ELAPSED=$(( $(date +%s) - START ))
echo
if [ "$FAIL" -eq 0 ]; then
    echo "FRESH CLONE CHECK: PASSED in ${ELAPSED} s (commit $(git rev-parse --short HEAD), node $(hostname), job ${SLURM_JOB_ID:-none})"
else
    echo "FRESH CLONE CHECK: FAILED after ${ELAPSED} s (see the FAIL lines above)"
    exit 1
fi
