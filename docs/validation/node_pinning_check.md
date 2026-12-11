# Node pinning and Slurm allocation check (3 Dec 2026)

Task: Verify final Slurm allocation and node-pinning evidence (Iñigo González del Rey).

## What was run

A small strong-scaling sweep with the node passed as the 4th argument, written to a new CSV so the accepted 35-run dataset was not touched. Submitted from node `julia` (the JupyterHub session), requesting `haskell`:

    CSV=results/timings/node_pinning_check_20261203.csv
    bash slurm/submit_strong_scaling.sh 2000 1 $CSV haskell

The script printed `Submitted 7 jobs on haskell`. The JupyterHub session was stopped so the 64-CPU job could start. Evidence was collected only after all jobs had finished, with `sacct`, `scripts/validate_timings.py` and the CSV columns. The raw output is in `node_pinning_evidence.txt`.

## Requested vs actual allocation

| Job | Configuration | Requested (`sbatch` line from `sacct SubmitLine`) | Allocated CPUs | Node | State | Exit code |
|---|---|---|---|---|---|---|
| 41956 | sequential | `--nodelist=haskell --cpus-per-task=2` | 2 | haskell | COMPLETED | 0:0 |
| 41957 | 1 worker | `--nodelist=haskell --cpus-per-task=2` | 2 | haskell | COMPLETED | 0:0 |
| 41958 | 2 workers | `--nodelist=haskell --cpus-per-task=4` | 4 | haskell | COMPLETED | 0:0 |
| 41959 | 4 workers | `--nodelist=haskell --cpus-per-task=8` | 8 | haskell | COMPLETED | 0:0 |
| 41960 | 8 workers | `--nodelist=haskell --cpus-per-task=16` | 16 | haskell | COMPLETED | 0:0 |
| 41961 | 16 workers | `--nodelist=haskell --cpus-per-task=32` | 32 | haskell | COMPLETED | 0:0 |
| 41962 | 32 workers | `--nodelist=haskell --cpus-per-task=64` | 64 | haskell | COMPLETED | 0:0 |

All 7 jobs got exactly the CPUs they asked for, on the requested node, including the 64-CPU job (the per-user maximum).

## CSV check

`validate_timings.py` on the new CSV: 7 rows, 7 configurations, `OK: timing CSV is valid`.

The CSV columns that record the job's CPU set, read with `os.sched_getaffinity` inside the job:

| Configuration | node | cpus | physical_cores |
|---|---|---|---|
| sequential | haskell | 2 | 1 |
| 1 worker | haskell | 2 | 1 |
| 2 workers | haskell | 4 | 2 |
| 4 workers | haskell | 8 | 4 |
| 8 workers | haskell | 16 | 8 |
| 16 workers | haskell | 32 | 16 |
| 32 workers | haskell | 64 | 32 |

So every job could run on one physical core per worker (2 hyperthreads each), as intended.

## What this does not show

- **Timings are not performance results.** 2,000 scenarios and 1 repetition only test the pipeline, and the node load was 57-60 during the runs, against 5-20 in the accepted sweep.
- **Per-worker CPU pinning is not verified.** `cpus` and `physical_cores` describe the CPU set of the whole job. The worker processes are not pinned to individual cores inside that set, so two workers can still share the two hyperthreads of one core. That is part of the separate task "Investigate pool chunk size, worker utilization and CPU affinity".
- **The 64-worker hyperthreading configuration** (64 workers on 64 logical CPUs) was not tested, because `benchmark.sh` and `run_benchmark.py` still require 2 CPUs per worker.
- The timing stages recorded per run are `load_s`, `compute_s`, `write_s`, `pool_startup_s` and `elapsed_s` (see `docs/timing_schema.md`). No other stage is measured.

## AI use

I wrote this check with support from Claude (Anthropic), which helped plan the test and draft the text. I ran the jobs (41956-41962) on the cluster, and the results come from their Slurm and `sacct` records in `node_pinning_evidence.txt`.
