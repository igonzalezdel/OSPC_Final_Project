# Weak Scaling: Python Multiprocessing

**Experiment C of [experiment_matrix_nov30.md](experiment_matrix_nov30.md).** With about 3,125 scenarios per worker, the run time stays flat from 1 to 2 workers, rises by about 24% at 4 workers, and then stays almost flat up to 32 workers (25.06 s, against 18.92 s with 1 worker). Weak-scaling efficiency is 1.00 at 2 workers, 0.81 at 4 and 0.75 at 32.

## 1. What weak scaling measures

In weak scaling the work **per worker** stays the same while the number of workers grows, so the total work grows with the workers. If the program scaled perfectly, every configuration would take the same time.

```
weak-scaling efficiency  E_w(p) = T(1) / T(p)
```

T(1) is the median elapsed time with 1 worker and T(p) the median with p workers. 1.0 means the time stayed flat; 0.75 means the run took a third longer than with 1 worker.

## 2. Setup

| Parameter | Value |
|---|---|
| Implementation | Python multiprocessing (`src/parallel.py`), Python kernel |
| Work per worker | 3,125 scenarios on average (matches 100,000 scenarios / 32 workers) |
| Workers and scenarios | 1 / 3,125 · 2 / 6,250 · 4 / 12,500 · 8 / 25,000 · 16 / 50,000 · 32 / 100,000 |
| Slurm CPUs | 2 per worker (one physical core per worker); 64 at 32 workers |
| Dataset, seed | Madrid Cercanías, 60 stations; seed 42 |
| Repetitions | 5 per configuration, run back to back inside one Slurm job |
| Node | `haskell` for every run, requested with `--nodelist=haskell` |
| Code version | git commit `c94f5a1` for every run |
| Slurm jobs | 41002 (1 worker), 41003 (2), 41004 (4), 41005 (8), 41006 (16), 41007 (32); 30 Nov 2026 |
| Chunk policy | default of `src/parallel.py`: 4 chunks per worker, handed out dynamically |
| Raw data | [timings/weak_scaling_haskell.csv](timings/weak_scaling_haskell.csv) (30 rows) |

Scenario IDs start at 0 for every size, so each smaller workload is the first part of the larger ones. Because the pool hands out chunks dynamically, 3,125 is the **average** number of scenarios per worker, not an exact assignment.

A smoke test ran first (job 41001: 2 workers, 2,000 scenarios, 1 repetition) to check the pipeline, node and CSV metadata. It is not part of the results.

### Commands used

From the repository root on the cluster, each configuration was submitted on its own, because `slurm/submit_strong_scaling.sh` uses one fixed scenario count:

```bash
mkdir -p logs results/timings
sbatch --nodelist=haskell --cpus-per-task=2  slurm/benchmark.sh multiprocessing 1  3125   5 results/timings/weak_scaling_haskell.csv python
sbatch --nodelist=haskell --cpus-per-task=4  slurm/benchmark.sh multiprocessing 2  6250   5 results/timings/weak_scaling_haskell.csv python
sbatch --nodelist=haskell --cpus-per-task=8  slurm/benchmark.sh multiprocessing 4  12500  5 results/timings/weak_scaling_haskell.csv python
sbatch --nodelist=haskell --cpus-per-task=16 slurm/benchmark.sh multiprocessing 8  25000  5 results/timings/weak_scaling_haskell.csv python
sbatch --nodelist=haskell --cpus-per-task=32 slurm/benchmark.sh multiprocessing 16 50000  5 results/timings/weak_scaling_haskell.csv python
sbatch --nodelist=haskell --cpus-per-task=64 slurm/benchmark.sh multiprocessing 32 100000 5 results/timings/weak_scaling_haskell.csv python
```

The 32-worker job needs all 64 CPUs a user may hold, so it only started after the JupyterLab session (2 CPUs) was stopped. After all six jobs had finished (`sacct`: COMPLETED, exit code 0:0), the CSV was checked:

```bash
python scripts/validate_timings.py results/timings/weak_scaling_haskell.csv --min-reps 5
```

Result: 30 rows, 6 configurations, "OK: timing CSV is valid". When repeating the experiment, use a new CSV file name, because `run_benchmark.py` appends rows.

## 3. Results

![Weak scaling: elapsed time and efficiency](plots/weak_scaling_elapsed_s.png)

Medians of 5 repetitions, in seconds:

| Workers | Scenarios | Elapsed | Min–max | Spread | Efficiency T(1)/T(p) | Compute | Pool start-up | Node load 1m |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3,125 | 18.92 | 18.67–19.10 | 2.3% | 1.00 | 18.79 | 0.12 | 12.3 |
| 2 | 6,250 | 18.98 | 18.86–19.33 | 2.5% | 1.00 | 18.86 | 0.11 | 13.2 |
| 4 | 12,500 | 23.43 | 23.29–23.82 | 2.3% | 0.81 | 23.24 | 0.17 | 15.0 |
| 8 | 25,000 | 24.20 | 23.49–28.08 | 18.9% | 0.78 | 23.82 | 0.34 | 23.4 |
| 16 | 50,000 | 24.07 | 23.39–24.24 | 3.5% | 0.79 | 23.33 | 0.69 | 23.3 |
| 32 | 100,000 | 25.06 | 24.95–25.44 | 2.0% | 0.75 | 23.57 | 1.36 | 32.5 |

The numbers behind the plot are in [plots/weak_scaling_elapsed_s.csv](plots/weak_scaling_elapsed_s.csv). Loading (about 0.002 s) and writing (at most 0.08 s) are negligible at every size.

## 4. Interpretation

**What the measurements show:**

- **1 to 2 workers: flat.** Twice the work with twice the workers takes the same time (18.92 s and 18.98 s).
- **2 to 4 workers: a step of about 24%.** Elapsed time rises from 18.98 s to 23.43 s. Almost all of it is in the computation phase (`compute_s` 18.86 s to 23.24 s); pool start-up changes by only 0.07 s.
- **4 to 32 workers: almost flat again.** The work grows eight times while the elapsed time rises by 7% (23.43 s to 25.06 s). Here the computation phase barely changes (23.24 s to 23.57 s), and most of the increase is the **measured pool start-up**, which grows with the number of workers (0.17 s to 1.36 s).

So beyond 4 workers the program keeps up with a growing workload well, and the remaining loss there is mostly a measured, growing start-up cost. The step between 2 and 4 workers is **observed but not explained**: `compute_s` covers both the workers' scenario work and the collection of their results, so it locates the extra time but does not show its cause. Possible causes, not tested here, include shared hardware (memory bandwidth, caches, CPU clock under load) and how the processes are placed on the cores.

The strong-scaling experiment also showed an efficiency step at a low worker count (between 4 and 8 workers, [scaling_interpretation.md](scaling_interpretation.md)). The two experiments use different total workloads, so their run times are not compared directly.

**The 8-worker outlier.** The first 8-worker repetition took 28.08 s; the other four took 23.49–24.25 s. It started within seconds of the 16-worker job on the same node (Section 5). It is kept in the data and only affects the spread, not the median.

## 5. Limitations and disclosures

- **Repetitions are consecutive.** The five repetitions of each configuration ran back to back inside one Slurm job, so their spread may understate the variation between separate allocations.
- **Some of our jobs overlapped on the node.** Jobs 41002–41004 (1, 2 and 4 workers) ran at the same time, and so did 41005 and 41006 (8 and 16 workers), all on `haskell`. Their combined load may have affected one another's timings, for example the 8-worker outlier; the cluster can also place up to two jobs on the same cores. Job 41007 (32 workers) ran on its own.
- **Node load is not contention.** The one-minute node load counts every process on the node, including our own workers, so it does not show that other work shared our allocated cores.
- **Allocated CPUs are not pinned cores.** Two Slurm CPUs per worker do not guarantee that each worker ran on its own physical core; CPU affinity was not recorded.
- **The workload per worker is small** (about 19 s with 1 worker), so fixed costs such as pool start-up weigh more here than in the 100,000-scenario strong-scaling runs.
- **64 workers not included.** The optional 64-worker / 64-logical-CPU (hyperthread) configuration was not run in this sweep. If it is added, it crosses the physical-core boundary and must be reported as such.

## 6. Reproducing the plot and table

From the repository root (the plot script needs matplotlib):

```bash
python scripts/plot_weak_scaling.py docs/timings/weak_scaling_haskell.csv --out-dir docs/plots
```

It refuses to mix rows from different nodes, seeds, kernels, code versions or scenarios-per-worker, and marks the plot PRELIMINARY if a configuration has fewer than 5 repetitions or a row was not run through Slurm. `--metric compute_s` plots the computation phase only.

## AI USE AND REFERENCES

The initial draft of this document and of `scripts/plot_weak_scaling.py` was developed with assistance from Claude (Anthropic, https://claude.ai).

I used Claude to understand the weak-scaling plan in the experiment matrix, prepare the Slurm commands, write the plot script, calculate the medians, efficiencies and time breakdown from the timing CSV, and improve and correct the wording of the documentation. I also used Claude to help with the structure and layout of the documentation and to clean it up.

I ran the smoke test and the six weak-scaling jobs on the cluster myself (Slurm jobs 41001–41007), validated the CSV with `scripts/validate_timings.py`, and checked the tables against the raw rows.

Prompts included requests to read `docs/experiment_matrix_nov30.md` and the Notion task, plan the weak-scaling jobs within the cluster limits, plot elapsed time against workers with a constant ideal line, and separate measured overhead from untested explanations.

**References**

- Matteo Turilli, *Operating Systems and Parallel Computing Group Assignment: Parallel Data Analytics on the HPC Cluster*.
- [Final HPC experiment matrix](experiment_matrix_nov30.md)
- [Benchmarking](benchmarking.md)
- [Timing CSV schema](timing_schema.md)
- [Strong-scaling interpretation](scaling_interpretation.md)
