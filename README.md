# Railway Disruption Simulation

**Operating Systems & Parallel Computing | Group 4 | IE University**

## 1. Overview

Our project studies how disruptions to Madrid's Cercanías railway network affect passenger journeys and how parallel computing can reduce the time needed to analyze these disruptions.

We use **Monte Carlo simulation** to generate scenarios in which railway connections are blocked or delayed. For each scenario, we apply the **Floyd–Warshall algorithm** to calculate shortest travel times between stations and measure the impact on network connectivity and passenger journeys.

The project has two objectives:

- **Disruption analysis:** Estimate the effect of blocked and delayed connections on passenger journeys
- **Performance analysis:** Compare sequential and parallel implementations, identify computational bottlenecks, and evaluate scalability on the University's HPC cluster

The main workload parameter is the number of simulated scenarios. This allows us to run small correctness tests before moving to larger performance experiments.

### Final results at a glance

All runs on the `haskell` node, 110,000 scenarios, seed 42, five repetitions per configuration (medians). Speedups compare like with like against the sequential baseline (job 43417: compute 658.23 s, elapsed 658.50 s).

| Configuration | Compute time (s) | Speedup | Efficiency per physical core |
|---|---:|---:|---:|
| Sequential Python, 1 core | 658.23 | 1.0x | 100% |
| Multiprocessing, 32 workers (one physical core each) | 21.79 | 30.2x | 94.4% |
| MPI, 32 ranks | 21.79 | 30.2x | 94.4% |
| Multiprocessing, 64 workers on 32 cores (SMT) | 17.77 | 37.1x | 116% |
| MPI, 64 ranks on 32 cores (SMT) | 17.99 | 36.6x | 114% |
| NumPy kernel, 1 worker (elapsed) | 33.25 | 19.8x | |
| NumPy kernel, 32 workers (elapsed) | 3.02 | 218x | |

Every parallel version gives the same scenario results as the sequential program (Section 9). Details: [paired MPI/multiprocessing results](docs/paired_mpi_multiprocessing_results.md), [NumPy results](docs/numpy_scaling.md), [technical documentation index](docs/README.md).

## 2. Dataset and Simulation

### Dataset

Our default dataset is located in `data/madrid_cercanias/` and represents 60 Madrid Cercanías stations.

| File | Description |
|---|---|
| `stations.csv` | Station identifiers and names |
| `network.csv` | Direct travel times between stations |
| `demand.csv` | Estimated daily passenger demand between stations |
| `metadata.json` | Data sources, assumptions, and limitations |

The railway network is represented by a symmetric adjacency matrix. Each entry contains the direct travel time between two stations, in minutes. Infinity (`inf`) indicates that no direct connection exists.

The passenger-demand matrix contains estimated daily journeys between each origin–destination pair. Demand can differ by direction, even though the railway network is undirected.

The dataset combines Renfe Cercanías GTFS timetable information with 2018 station-level ridership data. Origin–destination demand is estimated using a gravity model rather than directly observed. Further details are available in `data/madrid_cercanias/metadata.json`.

### Disruption scenarios

Each scenario starts from the original railway network and randomly modifies selected connections:

- **Blocked connection:** The link is removed by setting its travel time to infinity
- **Delayed connection:** Additional minutes are added to the link's travel time

The default simulation parameters are:

| Parameter | Default |
|---|---:|
| Random seed | 42 |
| Disruptions per scenario | 1–3 |
| Probability of blocking a selected connection | 0.5 |
| Additional delay | 5–30 minutes |

We use scenario-specific random-number streams to ensure that the same scenario can be reproduced regardless of which worker processes it.

### Simulation workflow

For each run, we:

1. Load the network and passenger-demand data
2. Calculate shortest travel times for the undisrupted network
3. Generate the requested disruption scenarios
4. Recalculate shortest travel times for each disrupted network
5. Compare the disrupted and original networks
6. Save the scenario results and aggregate statistics

Since scenarios are independent, they can be distributed among multiple worker processes.

### Impact metrics

We calculate three metrics for each scenario:

| Metric | Definition | Unit |
|---|---|---|
| `disconnected_pairs` | Previously connected station pairs that become unreachable after the disruption, counting each unordered pair once | Station pairs |
| `lost_trips` | Estimated daily passenger demand between origin–destination pairs that were reachable before but become unreachable afterward | Trips/day |
| `extra_delay_min` | Additional shortest travel time multiplied by estimated daily demand, summed over journeys that remain connected | Passenger-minutes/day |

A blocked connection does not necessarily make stations unreachable, since alternative routes may exist.

We count each disconnected station pair once, but passenger-based metrics include both travel directions because demand can differ between them. Journeys that become impossible are counted under `lost_trips`, not `extra_delay_min`.

These metrics describe **estimated impacts under simulated disruptions**, not observed passenger cancellations or delays.

The full definitions are available in `docs/interface.md`.

## 3. Repository Structure

The main files used in the current simulation workflow are:

```text
OSPC_Final_Project/
├── data/madrid_cercanias/     # Railway network and demand data
├── src/
│   ├── railway_data.py        # Data loading and validation
│   ├── scenarios.py           # Disruption scenario generation
│   ├── sequential.py          # Sequential Floyd-Warshall
│   ├── numpy_version.py       # NumPy-vectorized Floyd-Warshall
│   ├── simulation.py          # Sequential Monte Carlo simulation
│   ├── parallel.py            # Multiprocessing simulation (Python or NumPy kernel)
│   └── mpi_simulation.py      # MPI (mpi4py) simulation
├── slurm/                     # HPC job submission scripts
├── scripts/                   # Validation and benchmarking utilities
├── tests/                     # Correctness tests
├── docs/                      # Technical documentation and evidence
├── report.md                  # Working notes on individual contributions
├── requirements.txt           # Python packages (for use outside the cluster)
└── README.md
```

`report.md` contains working notes on individual contributions. It is **not** the final project report: the final report will be submitted separately as a PDF, as required by the assignment.

Repository: https://github.com/igonzalezdel/OSPC_Final_Project

## 4. HPC Setup

We run the project on the IE University HPC cluster through JupyterLab:

https://jupyter.iesci.tech:8085

Open a terminal and navigate to the repository:

```bash
cd ~/OSPC_Final_Project
```

### Software environment

The environment used for our verified checkpoint runs was:

| Component | Version |
|---|---|
| Python | 3.11.5 |
| NumPy | 1.26.2 |
| SciPy | 1.11.4 |
| EESSI module | `SciPy-bundle/2023.11-gfbf-2023b` |

Load the scientific Python environment:

```bash
type module >/dev/null 2>&1 || source /cvmfs/software.eessi.io/versions/2023.06/init/bash
module load SciPy-bundle/2023.11-gfbf-2023b
module load mpi4py/3.1.5-gompi-2023b       # only for the MPI version
module load matplotlib/3.8.2-gfbf-2023b    # only for the plot scripts
```

Outside the cluster, `pip install -r requirements.txt` installs the same packages (mpi4py also needs an MPI library such as OpenMPI).

Verify that the required libraries are available:

```bash
python --version
python -c "import numpy, scipy; print(numpy.__version__, scipy.__version__)"
```

The module must be loaded again when opening a new terminal session. Our Slurm scripts load it automatically.

All commands below should be executed from the repository root.

## 5. Quick Start: Small Reproducible Run

We use a small configuration with **five scenarios and seed 42** to verify the execution and correctness of the sequential and multiprocessing implementations.

This configuration completed in well under five minutes on the HPC cluster during our November 15, 2026 tests. Slurm queue waiting time is separate.

### Step 1 — Run the sequential simulation

```bash
python -m src.simulation --scenarios 5 --seed 42 --out results/readme_seq_test
```

This runs five disruption scenarios using the sequential implementation and saves the results to:

```text
results/readme_seq_test/
├── scenarios.csv
└── summary.json
```

The output directory is created automatically.

### Step 2 — Run the multiprocessing simulation

```bash
python -m src.parallel --workers 2 --scenarios 5 --seed 42 --kernel python --out results/readme_par_test
```

This runs the same scenarios using two worker processes.

The `--kernel python` option selects the same Floyd–Warshall implementation used by the sequential baseline.

Results are saved to:

```text
results/readme_par_test/
├── scenarios.csv
└── summary.json
```

### Step 3 — Compare the results

```bash
diff -u results/readme_seq_test/scenarios.csv results/readme_par_test/scenarios.csv
echo $?
```

The `diff` command compares the CSV files line by line.

If the files are identical, it prints nothing and returns exit code `0`.

**Verified result:** Our sequential and two-worker multiprocessing runs produced identical CSV files on November 15, 2026.

This verifies equivalence for the small tested configuration. Broader correctness checks are available in `tests/` and `scripts/check_equivalence.py`.

**Note:** The interactive JupyterLab session used for this test had access to two logical CPUs on one physical core. The two workers therefore shared a core. These runs verify functionality but are not suitable for measuring parallel speedup.

## 6. Running Jobs with Slurm

Slurm is the workload manager used to schedule jobs and allocate computing resources on the HPC cluster.

We use direct terminal execution for small tests and debugging. Performance measurements for the project must be obtained through Slurm batch jobs.

### Sequential batch job

Submit a five-scenario sequential simulation:

```bash
sbatch slurm/baseline_run.sh 5
```

The existing script requests:

| Resource | Allocation |
|---|---|
| Tasks | 1 |
| CPUs per task | 1 |
| Memory | 8 GB |
| Maximum wall time | 45 minutes |

The time limit is the maximum permitted job duration, not the expected runtime of this small test.

Slurm returns a job ID when the submission is accepted.

Check active jobs:

```bash
squeue -u "$USER"
```

Check the result of a particular job, replacing `JOB_ID` with the number returned by Slurm:

```bash
sacct -j JOB_ID --format=JobID,JobName,State,ExitCode,Elapsed
```

A successful execution should report `COMPLETED` and exit code `0:0`.

The job log is written to:

`baseline_run_JOB_ID.out`

For five scenarios, the simulation outputs are saved in `results/baseline_5/`.

### Verify the Slurm results

Compare the batch-job output with the direct sequential run:

```bash
diff -u results/readme_seq_test/scenarios.csv results/baseline_5/scenarios.csv
echo $?
```

An exit code of `0` confirms that the CSV files match.

Our verified Slurm execution on November 15, 2026 produced:

| Field | Result |
|---|---|
| Job ID | 30332 |
| Node | `haskell` |
| State | `COMPLETED` |
| Exit code | `0:0` |
| Slurm elapsed time | 1 second |
| Comparison with direct sequential run | Identical results |

The execution log is preserved in `docs/validation/baseline_run_30332.out`.

### Multiprocessing batch job

The repository also includes `slurm/parallel_run.sh` for executing multiprocessing simulations through Slurm.

For example, the script supports the following two-worker configuration:

```bash
sbatch --cpus-per-task=4 slurm/parallel_run.sh 2 5 1
```

The arguments specify:

- `--cpus-per-task=4`: Four logical CPUs
- `2`: Two worker processes
- `5`: Five scenarios
- `1`: One repetition

On this cluster, each physical core has two hardware threads. We therefore request two logical CPUs per worker when allocating one physical core per worker.

The script is configured to write:

- Scenario results to `results/parallel_w2_5_rep1/`
- Timing records to `results/timings_multiprocessing.csv`
- Slurm output to `parallel_run_JOB_ID.out`

This script is for small example runs. The final benchmarks used `slurm/paired_comparison.sh` (multiprocessing and MPI in the same job) and `slurm/benchmark.sh`; see Section 8.

## 7. Understanding the Output Files

Each simulation produces two main files.

### `scenarios.csv`

Contains one row per simulated disruption scenario:

```text
scenario,n_disruptions,n_blocked,disconnected_pairs,lost_trips,extra_delay_min
```

The first three columns identify the scenario and its disruptions. The remaining columns contain the calculated passenger-impact metrics.

### `summary.json`

Contains:

- Simulation configuration and random seed
- Number of scenarios and stations
- Dataset information and metric units
- Mean, median, maximum, and total for each metric
- Execution timing breakdown
- Software versions and available execution metadata

The sequential version records input loading, scenario generation, shortest-path computation, and output-writing times.

The multiprocessing version additionally records worker startup time, allowing us to examine parallelization overhead.

Aggregate totals are calculated across the simulated scenarios. They should not be interpreted as observed impacts across actual calendar days.

## 8. Performance Experiments

The five-scenario examples above are intended for correctness and reproducibility checks. They are not used to calculate official speedup or parallel efficiency.

### Sequential baseline and profiling

Profiling a preliminary run of 100,000 scenarios (603.7 s, 99% CPU use, peak memory 5.53 GiB) showed that the workload is CPU-bound and that Floyd–Warshall takes 98.7% of the profiled time ([docs/profiling/profiling.md](docs/profiling/profiling.md)).

The final workload is **110,000 scenarios**. Five one-core runs on `haskell` (job 43417, commit `9e6ff7e`) took a median of **658.50 s elapsed** (range 654.75–693.46 s) and **658.23 s compute**, so every run is above the required 10 minutes ([validation report](docs/validation/sequential_workload_validation_43417.md), [data](docs/timings/final_sequential_validation.csv)).

### Final strong scaling: multiprocessing and MPI (1–64 workers)

Multiprocessing and MPI were measured **inside the same Slurm job** for each worker count, alternating their order over five repetitions, so both saw the same node and load. Up to 32 workers each worker had one whole physical core (2 logical CPUs, pinned); at 64 workers each had one logical CPU, so two workers share each of the 32 physical cores (simultaneous multithreading, SMT).

| Workers | MP compute (s) | MPI compute (s) | MP speedup | MPI speedup | MP efficiency | MPI efficiency |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 661.70 | 663.78 | 0.99x | 0.99x | 99.5% | 99.2% |
| 2 | 332.47 | 332.09 | 1.98x | 1.98x | 99.0% | 99.1% |
| 4 | 167.33 | 171.18 | 3.93x | 3.85x | 98.3% | 96.1% |
| 8 | 84.22 | 84.47 | 7.82x | 7.79x | 97.7% | 97.4% |
| 16 | 42.41 | 42.99 | 15.52x | 15.31x | 97.0% | 95.7% |
| 32 | 21.79 | 21.79 | 30.21x | 30.20x | 94.4% | 94.4% |
| 64 (SMT) | 17.77 | 17.99 | 37.05x | 36.59x | 115.8% | 114.4% |

Efficiency is per physical core, so at 64 workers it divides by 32: values above 100% show the extra throughput of SMT (about 23% more work than 32 workers), not superlinear scaling per worker.

![Compute speedup, multiprocessing and MPI](docs/plots/paired_compute_speedup.png)

- Full analysis: [docs/paired_mpi_multiprocessing_results.md](docs/paired_mpi_multiprocessing_results.md)
- Summary and per-repetition data: [paired_campaign_summary.csv](docs/timings/paired_campaign_summary.csv), [paired_campaign_repetitions.csv](docs/timings/paired_campaign_repetitions.csv)
- Original per-job CSVs and Slurm logs: [docs/timings/paired_raw/](docs/timings/paired_raw/), [docs/validation/paired_logs/](docs/validation/paired_logs/)

### NumPy vectorization

Replacing two of the three Floyd–Warshall loops with NumPy operations makes one worker about **20x faster** than sequential Python. With 32 workers the whole workload takes about 3 s (**218x** in elapsed time), but at that size pool start-up (1.35 s) is as long as the computation, so efficiency drops to 34%. See [docs/numpy_scaling.md](docs/numpy_scaling.md).

### MPI version

`src/mpi_simulation.py` splits the scenario IDs into contiguous blocks, one per rank; rank 0 broadcasts the data and gathers the results. The median recorded MPI communication time per configuration is at most 0.0079 s (final paired campaign, [paired_campaign_summary.csv](docs/timings/paired_campaign_summary.csv)). See [docs/README_mpi.md](docs/README_mpi.md) and the comparison above.

### Weak scaling

With about 3,125 scenarios per worker (1 worker = 3,125 scenarios, 32 workers = 100,000), and workers pinned to physical cores, run time stays close to 20 s from 1 to 16 workers and reaches 21.7 s at 32 workers: a weak-scaling efficiency of **91.9%** (jobs 44150–44155, 9 Dec). The first campaign (30 Nov), run before pinning was introduced, reached 75.5%, with most of the loss between 2 and 4 workers. The two campaigns also differ in date, code version and node load, so not all of the improvement can be attributed to pinning. See [docs/weak_scaling.md](docs/weak_scaling.md); data: [weak_scaling_pinned_haskell.csv](docs/timings/weak_scaling_pinned_haskell.csv); plot: [weak_pinned/weak_scaling_elapsed_s.png](docs/plots/weak_pinned/weak_scaling_elapsed_s.png).

### Chunk size and CPU affinity (Experiment E)

Without pinning, the operating system sometimes placed two workers on the same physical core, which slowed both. Pinning each worker to its own core made compute 1.22–1.38x faster at 8–32 workers, while changing the chunk size from 4 to 64 chunks per worker changed it by less than 5%. The final benchmarks therefore pin workers and keep 4 chunks per worker. See [docs/chunk_affinity_experiment.md](docs/chunk_affinity_experiment.md).

### Which connections matter most

Closing each of the 63 connections on its own, 40 cut part of the network. The two approaches to Madrid-Atocha (from Asamblea de Madrid-Entrevías and from Embajadores) are the most critical: each closure cuts about 16% of the 853,902 daily trips. In the central section closures rarely cut stations but cause long detours, led by Nuevos Ministerios – Chamartín (about 100,000 extra passenger-hours per day). See [docs/link_criticality.md](docs/link_criticality.md); reproduce with `python scripts/link_criticality.py --scenarios 110000 --out docs/link_criticality` (about 1 minute).

### How to reproduce the final benchmarks

From the repository root on the cluster. Run one job at a time from an account (see Troubleshooting):

```bash
mkdir -p logs
# Multiprocessing and MPI, same job: 2 CPUs per worker for 1-32 workers
sbatch --nodelist=haskell --cpus-per-task=64 slurm/paired_comparison.sh 32 110000 5
# 64 workers on 64 logical CPUs (32 physical cores)
sbatch --nodelist=haskell --cpus-per-task=64 slurm/paired_comparison.sh 64 110000 5
```

Rebuild the summary tables and plots from the archived CSVs (no new cluster run needed):

```bash
module load matplotlib/3.8.2-gfbf-2023b
python scripts/analyze_paired_comparison.py      # reads docs/timings/paired_raw/
python scripts/plot_paired_comparison.py
```

### Where to find the loading, computation and writing times

The assignment requires computation to be timed separately from loading the data and writing the results. Every timing row records these separately:

| Column | Meaning |
|---|---|
| `load_s` | Time to load the railway network and passenger demand |
| `compute_s` | Time to generate the scenarios and run the simulation |
| `write_s` | Time to write the results |
| `pool_startup_s` | Time to start the worker processes (multiprocessing only) |
| `elapsed_s` | Total time of the run, including pool start-up |

- Raw values for every run: [docs/timings/strong_scaling_haskell.csv](docs/timings/strong_scaling_haskell.csv)
- Median breakdown per worker count: Section 6 of [docs/serial_fraction_estimate.md](docs/serial_fraction_estimate.md)
- Column definitions: [docs/timing_schema.md](docs/timing_schema.md) and [docs/benchmarking.md](docs/benchmarking.md)

`elapsed_s` already includes `pool_startup_s`, so the two must not be added together.

### Serial fraction (Amdahl's law)

From the final speedups, the Karp–Flatt effective serial fraction e = (1/S − 1/p) / (1 − 1/p) is about **0.2%** at 16–32 workers (0.21% and 0.19% for multiprocessing). Profiling estimated that 0.54% of the sequential run is spent outside the shortest-path and metric computation (loading, scenario generation and writing), but scenario generation also runs in parallel in the parallel versions, so it is not part of their serial fraction. Above 32 workers the formula no longer applies, because the 64 workers share 32 physical cores.

The full analysis, with the Amdahl fit for each series, the Karp–Flatt metric per worker count, the start-up overhead model, the pinned/unpinned cross-check and the resource cost in core-hours, is in [docs/amdahl_analysis.md](docs/amdahl_analysis.md) (fitted serial fraction 0.192% for multiprocessing compute time; reproduce with `python scripts/analyze_amdahl.py`).

The earlier estimates in [docs/serial_fraction_estimate.md](docs/serial_fraction_estimate.md) (1.09% at 32 workers) come from the preliminary November sweep below, which ran without CPU pinning. To reproduce them: `python scripts/estimate_serial_fraction.py`.

### Preliminary strong scaling (November 17 checkpoint)

The first sweep (100,000 scenarios, Slurm jobs 30693–30699, commit `05edb4e`, no CPU pinning) reached 23.9x and about 74.7% efficiency at 32 workers. These figures use the historical denominator, the one-worker multiprocessing pool. The final results above use the pure sequential program instead (job 43417), so the two sets of speedups are not directly comparable. The lower efficiency than in the final campaign is explained by the affinity problem found in Experiment E. Data and plots: [strong_scaling_haskell.csv](docs/timings/strong_scaling_haskell.csv), [plot](docs/plots/strong_scaling_elapsed_s.png), [benchmark methodology](docs/benchmarking.md). The older `docs/timings/strong_scaling.csv` mixes nodes and must not be used.

To submit a new sweep of this kind, use a new CSV name for every sweep (the runner appends rows) and give the node so all jobs run on the same one:

```bash
CSV=results/timings/strong_scaling_$(date +%Y%m%d_%H%M).csv
bash slurm/submit_strong_scaling.sh 100000 5 "$CSV" haskell
# when squeue shows no railway_benchmark job left:
python scripts/validate_timings.py "$CSV" --min-reps 5
```

## 9. Validation and Reproducibility

Every parallel version is compared with the sequential program on the same data and seed: integer results must match exactly, and extra delay within a relative 1e-9 / absolute 1e-6 passenger-minute tolerance. All completed checks below were bit-identical. One exception is noted under the table: the final pinned 64-worker pool has no direct equivalence evidence.

| Check | Configurations | Evidence |
|---|---|---|
| Multiprocessing, Python kernel (earlier, unpinned pool) | 1–64 workers | [final_equivalence_check.md](docs/validation/final_equivalence_check.md) (jobs 42344, 42347), [ht64_equiv_42437.out](docs/ht64_equiv_42437.out) |
| Multiprocessing, NumPy kernel | 1–32 workers | jobs 42348, 42962 ([numpy_equiv_42962.out](docs/validation/numpy_equiv_42962.out)) |
| MPI | 1–32 ranks; 64 ranks | [mpi_equivalence_42255.log](docs/validation/mpi_equivalence_42255.log); [mpi_equivalence_64ranks_43864.out](docs/validation/mpi_equivalence_64ranks_43864.out) |
| Final pool settings (pinned, 4 chunks per worker) | 1–32 workers | [final_pool_config_check.md](docs/validation/final_pool_config_check.md) (jobs 43856, 43857) |
| Unit tests | `python -m pytest -q` | `tests/` |

**Limitation: pinned 64-worker pool.** The 64-worker benchmark used the pinned pool (`--pin`) and completed, but its exact equivalence check did not: jobs 43896 to 43899 (8 Dec) and job 46037 (14 Dec, from a second account) failed at pool start-up with a semaphore error, so no outputs were compared. This is a start-up failure, not a numerical mismatch, and its trigger is unresolved. The 64-worker equivalence evidence is therefore the earlier unpinned pool check (the first row) and MPI with 64 ranks. Details: [final_pool_config_check.md](docs/validation/final_pool_config_check.md).

**Fresh-clone check.** `slurm/fresh_clone_check.sh` clones the repository into a new folder, runs the tests, the sequential, multiprocessing, NumPy and MPI versions on a small workload, compares their outputs, rebuilds the tables and figures from the committed CSVs (paired comparison, Amdahl analysis, weak scaling, chunk experiment) and reruns the connection ranking, checking that the regenerated CSVs are identical to the committed ones ([guide](docs/fresh_clone_guide.md)).

Generated `results/` and `logs/` directories are excluded from Git. The raw timing CSVs, logs, plotting code and Slurm scripts behind every reported number are committed under `docs/`, `scripts/` and `slurm/`.

## 10. Troubleshooting

| Problem | Suggested check |
|---|---|
| `ModuleNotFoundError: No module named 'numpy'` | Load `SciPy-bundle/2023.11-gfbf-2023b` in the current terminal |
| Python cannot find project modules or input data | Confirm that the command is being run from the repository root |
| Job no longer appears in `squeue` | Use `sacct` to check whether it completed or failed |
| Warning about insufficient physical cores | Check the Slurm CPU allocation relative to the worker count |
| JupyterLab server stops or restarts | Reopen the terminal, return to the repository, and reload the module |
| Benchmark runner cannot be found | Confirm that the required benchmarking code has been merged into the current branch |
| `ModuleNotFoundError: No module named 'matplotlib'` | `module load matplotlib/3.8.2-gfbf-2023b` |
| A 64-CPU job stays `PENDING` | The account is at its CPU limit; check `squeue -u $USER -o "%i %T %R"` for the reason |
| Workers crash at start-up with `FileNotFoundError` in `SemLock._rebuild` and the pool keeps restarting them | The pool's semaphore files in `/dev/shm` could not be reopened. We saw this in the pinned 64-worker equivalence check (jobs 43896 to 43899 and 46037), also with no overlapping jobs, from a second account, and in the 8 Dec attempts also without pinning, so neither overlapping jobs nor pinning explains it and the cause is unresolved. Check `sacct` for overlapping jobs, close other JupyterHub sessions, resubmit, and see [final_pool_config_check.md](docs/validation/final_pool_config_check.md) |


## AI USE AND REFERENCES

**How we used AI in this project.** We used Claude (Anthropic) and ChatGPT (OpenAI) extensively, as guides throughout the project: to explain concepts we were learning (Slurm, MPI, Amdahl's law, NumPy broadcasting), to review our code and reasoning, to help us debug and interpret slow or failing cluster jobs, and to generate drafts of code and documentation. Several files and sections started from AI-generated drafts; each file states the assistance it received. We worked through those drafts ourselves: the team chose the dataset and the research question, decided on the approach, adapted and tested the code, ran every experiment on the HPC cluster, checked every reported number against the committed timing data and logs, and decided what went into the repository and the report.

**Where AI helped and where we had to correct it.** AI helped most with explaining new concepts, first drafts of code and documentation, and finding the cause of errors. Its output was not always right, and we checked it before using it. Three examples:

- **The 64-worker failure.** An AI explanation blamed overlapping jobs. The Slurm accounting records (`sacct`) showed that the jobs did not overlap, so we rejected it and documented what we could establish ([final_pool_config_check.md](docs/validation/final_pool_config_check.md)).
- **The fresh-clone check.** An AI-extended version of `slurm/fresh_clone_check.sh` failed on the cluster (job 44719): another `tests` package installed on the cluster shadowed ours. We found the cause, added `tests/__init__.py`, and the check passed (job 44723).
- **The AI notes themselves.** An AI-suggested rewording of these acknowledgments understated how much we had used AI. We restored the original, more accurate wording (commit `fb750e5`).

We also checked every number in AI-assisted text against the committed logs and CSV files. Where we quote text written by an AI tool, it is in quotation marks. Each file's own note describes the prompts used for it; the exact wording was not kept.

This README was prepared with assistance from ChatGPT (OpenAI, https://chatgpt.com).

ChatGPT was used to support the organization and refinement of the documentation, clarify technical explanations, and improve the clarity and reproducibility of the instructions.

Prompts included requests to:

- Explain HPC commands, execution workflows, and performance concepts
- Clarify simulation outputs and benchmark results
- Review documentation for accuracy, clarity, and completeness
- Improve the organization and presentation of existing project information

The README was reviewed and validated by its author against the project's implementation, available documentation, and recorded HPC results. Commands and experiments described as completed were executed on the University HPC cluster, with their results checked against the corresponding outputs.

**Checkpoint reproducibility review (Masih Ghadbeygi, 16 Nov 2026)**

The initial draft of the checkpoint reproducibility additions in Sections 3 and 8 was developed with assistance from Claude (Anthropic, https://claude.ai).

I used Claude to understand the existing benchmark scripts and timing files, check the README commands and links against the repository, identify the node-selection limitation, and improve and correct the wording of the documentation. I also used Claude to help with the structure and layout of the documentation and to clean it up.

I also checked the README commands, links and figures against the repository and the committed timing CSV.

Prompts included requests to compare the README with `slurm/submit_strong_scaling.sh`, `docs/benchmarking.md` and `docs/timings/strong_scaling_haskell.csv`, document where the loading, computation and writing times are recorded, link the serial-fraction analysis, and separate what the November 17 checkpoint verifies from what is still planned. After Alexandra's review on 17 Nov, I also used Claude to update the sweep instructions (a new CSV per sweep, and waiting for all jobs before validating), and to update the node-selection text after Iñigo's fix to the submit script.

**Final results update (December 2026)**

The final-results sections (results at a glance, Sections 8 and 9, and the new troubleshooting rows) were drafted with assistance from Claude (Anthropic, https://claude.ai), from the committed timing CSVs and validation logs. Every number was copied from `docs/timings/paired_campaign_summary.csv`, `docs/timings/final_sequential_validation.csv`, `docs/timings/final_numpy_scaling_v2.csv` or the linked documents, and the team checked the text and links against the repository before merging.

**References**

- Matteo Turilli, *Operating Systems and Parallel Computing Group Assignment: Parallel Data Analytics on the HPC Cluster*.
- [Technical documentation](docs/README.md)
- [Railway dataset and source information](data/madrid_cercanias/metadata.json)
- [Railway data interface](docs/interface.md)
- [Sequential Monte Carlo implementation](src/simulation.py)
- [Parallel multiprocessing implementation](src/parallel.py)
- [Benchmarking methodology](docs/benchmarking.md)
- [Baseline profiling](docs/profiling/profiling.md)
- [Timing CSV specification](docs/timing_schema.md)
- [Checkpoint validation](docs/validation/checkpoint_smoke_test.md)
- [Strong-scaling results](docs/plots/strong_scaling_elapsed_s.png)
- [Raw benchmark measurements](docs/timings/strong_scaling_haskell.csv)
