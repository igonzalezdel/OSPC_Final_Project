# NumPy vectorization: correctness and strong scaling (5-6 Dec 2026)

Task: Validate and benchmark NumPy vectorization (Iñigo González del Rey).

The project uses two parallel approaches at different levels, as confirmed by the professor:

1. **Across scenarios:** the multiprocessing pool (`src/parallel.py`) gives each worker a share of the scenarios.
2. **Within a scenario:** the NumPy kernel (`--kernel numpy`) replaces the two inner Python loops of Floyd-Warshall with array operations on the whole matrix.

This document checks that the NumPy kernel gives the same results, measures it at the final workload, and compares it with the pure sequential Python program.

## Setup

| Parameter | Value |
|---|---|
| Dataset | `data/madrid_cercanias`, 60 stations |
| Scenarios | 110,000 (final workload, see `validation/sequential_baseline_110000.md`) |
| Seed | 42 |
| Node | `haskell`, pinned with `--nodelist=haskell` |
| CPUs | 2 per worker (one physical core per worker) |
| Threads | `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1` (set in `slurm/benchmark.sh`) |
| Code | commit `ac1cfd9`, Python 3.11.5, NumPy 1.26.2 |
| Repetitions | 5 per worker count |

## 1. Correctness

`scripts/check_equivalence.py --scenarios 500 --workers 1 2 4 8 16 32 --kernel numpy`, job 42962 on `haskell` (16 CPUs; this job checks results only, not speed). Log: `validation/numpy_equiv_42962.out`.

    PASS  workers=1 ... workers=32  (500 scenarios, bit-identical)
    RESULT: all worker counts match the sequential run

The NumPy kernel gives exactly the same scenario results as the sequential Python program for every worker count.

## 2. Smoke test

`bash slurm/submit_numpy_scaling.sh 2000 1 results/timings/numpy_smoke_20261205.csv haskell` (jobs 42963-42968). All six configurations ran with the NumPy kernel, on `haskell`, with the requested CPUs. File: `validation/numpy_smoke_20261205.csv`.

The six jobs started almost at the same moment and two of them wrote the CSV header, so the file had a repeated header line. No timing row was lost; the extra header was removed before validation. The file lock in `run_benchmark.py` does not seem to protect against this on the cluster's shared file system. For the final sweeps each worker count therefore wrote its own CSV, and the files were merged afterwards.

## 3. First sweep: discarded because of node load

File: `timings/final_numpy_scaling.csv` (jobs 43046-43051, 5 Dec). The node load was 56-64 during the whole sweep. The results were not consistent: 1 worker took 34.0-34.3 s, but the five 2-worker runs took 21.1, 28.7, 32.4, 32.6 and 32.7 s (36% spread), and 4 workers had a 19% spread.

Pool startup was only 0.11-0.21 s in those runs, so the variation came from the computation itself. A rerun of 2 workers on 6 Dec (`timings/final_numpy_w2_rerun.csv`, job 43170, load 19-30) took 16.8 s with a 0.5% spread. The full sweep was then repeated with a lower node load. The first sweep is kept as evidence of how much a busy node can change the results.

## 4. Final sweep

File: `timings/final_numpy_scaling_v2.csv`, jobs 43173-43178 (6 Dec), node load 7.5-15.

| Workers | Median (s) | Min-max (s) | Spread | Pool speedup | Efficiency |
|---|---|---|---|---|---|
| 1 | 33.25 | 33.16-33.61 | 1.4% | 1.00x | 100% |
| 2 | 16.87 | 16.84-16.92 | 0.5% | 1.97x | 99% |
| 4 | 8.63 | 8.62-8.63 | 0.1% | 3.85x | 96% |
| 8 | 6.09 | 5.71-6.55 | 13.7% | 5.46x | 68% |
| 16 | 3.69 | 3.46-3.92 | 12.3% | 9.01x | 56% |
| 32 | 3.02 | 2.98-3.15 | 5.8% | 11.01x | 34% |

Pool speedup = median with 1 NumPy worker / median with p workers.

### Where the time goes (medians)

| Workers | Elapsed | Compute | Ideal compute (1-worker compute / p) | Pool startup | Load + write |
|---|---|---|---|---|---|
| 1 | 33.25 | 33.02 | 33.02 | 0.10 | 0.09 |
| 2 | 16.87 | 16.64 | 16.51 | 0.10 | 0.09 |
| 4 | 8.63 | 8.32 | 8.25 | 0.17 | 0.09 |
| 8 | 6.09 | 5.62 | 4.13 | 0.34 | 0.09 |
| 16 | 3.69 | 2.89 | 2.06 | 0.67 | 0.09 |
| 32 | 3.02 | 1.51 | 1.03 | 1.35 | 0.09 |

Two things limit the scaling:

- **From 4 to 8 workers, the computation itself gets slower.** Compute at 8 workers is 5.62 s against an ideal 4.13 s (36% more), while startup is only 0.34 s. The Python-kernel sweep (`timings/strong_scaling_haskell.csv`) shows the same step between 4 and 8 workers, so the cause is in how the workers run on the node, not in the kernel. This belongs to the task "Investigate pool chunk size, worker utilization and CPU affinity".
- **At 32 workers, starting the pool takes as long as the computation.** Pool startup grows by about 0.04 s per worker and reaches 1.35 s, against 1.51 s of compute. With NumPy each worker only has about one second of work, so this fixed cost limits the speedup. With the slower Python kernel the same startup cost is a much smaller share of the run.

## 5. Comparison with pure sequential Python

The pure sequential Python program (`src/simulation.py`) has been measured at 110,000 scenarios nine times on `haskell`: 631.7 s (pilot, job 42251) and 659.5-779.0 s (job 42756, median 672.4 s). These runs are documented in `validation/sequential_baseline_110000.md` and were taken on 4-5 Dec, partly under high node load, so they do not have the same conditions as the NumPy sweep.

| Configuration | Median (s) | Speedup vs 660 s | Range vs 632-779 s |
|---|---|---|---|
| Sequential Python | ~660 | 1x | |
| NumPy, 1 worker | 33.25 | 20x | 19-23x |
| NumPy, 32 workers | 3.02 | 219x | 209-258x |

The 660 s reference is the median of the three runs of job 42756 taken before the restart (node load 5-14). When the team's final sequential baseline is available, these speedups should be recalculated with it.

- **Vectorization alone** gives about 20x: one NumPy worker against the sequential Python program.
- **Vectorization plus 32 workers** gives about 219x: from about 11 minutes to 3 seconds.

## Limitations

- **The 1-worker NumPy run is a pool-based proxy, not a pure serial NumPy program.** It runs through the multiprocessing driver, so it includes pool startup (0.10 s) and passing results between processes. Given that startup is 0.3% of its runtime, the 20x figure is a fair estimate of the vectorization benefit.
- **The sequential baseline was not measured in the same session as the NumPy sweep** (see section 5).
- **Spread is 12-14% at 8 and 16 workers**, even with a low node load.
- **The repeated-header problem** in the shared timing CSV (section 2) can come back whenever several jobs start at the same time and write to one file.

## How to reproduce

From the repository root on the cluster:

    sbatch --nodelist=haskell --cpus-per-task=16 --mem=8G --time=00:30:00 --job-name=numpy_equiv \
        --output=logs/numpy_equiv_%j.out \
        --wrap 'bash -c "source /cvmfs/software.eessi.io/versions/2023.06/init/bash && module load SciPy-bundle/2023.11-gfbf-2023b && export OMP_NUM_THREADS=1 && python scripts/check_equivalence.py --scenarios 500 --workers 1 2 4 8 16 32 --kernel numpy"'

    for W in 1 2 4 8 16 32; do
        sbatch --nodelist=haskell --cpus-per-task=$((2*W)) slurm/benchmark.sh \
            multiprocessing $W 110000 5 results/timings/final_numpy_v2_w${W}.csv numpy
    done

Stop the JupyterHub server before the 32-worker job (it needs 64 CPUs, the per-user limit). When all jobs have finished, merge the six files and validate:

    python scripts/validate_timings.py results/timings/final_numpy_scaling_v2.csv --min-reps 5
