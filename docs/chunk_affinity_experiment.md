# Experiment E: Pool Chunk Size, Worker Utilization and CPU Affinity

**December 5, 2026.** Results of Experiment E from [experiment_matrix_nov30.md](experiment_matrix_nov30.md). The question was why the multiprocessing pool loses efficiency from 8 workers onward (80% at 8 workers in the November strong-scaling run) while MPI keeps 98% at 8 ranks. The professor suggested two explanations: load imbalance in the last round of chunks, and pool workers that are not pinned to CPUs. We treated both as hypotheses and measured them.

## 1. Setup

| Item | Value |
|---|---|
| Node | `haskell`, `--nodelist=haskell` |
| Commit | `86ceb65` (branch `antoni-chunk-experiment`) |
| Workload | 100,000 scenarios, seed 42, Python kernel |
| Workers | 8, 16, 32 (one Slurm job each: 42386, 42387, 42388) |
| CPUs requested | 2 x workers (Slurm counts both hyperthreads of a core), so every worker can have a physical core |
| Chunks per worker | 1, 4 (current default), 16, 64 |
| Pinning | off: Linux places the workers; on: worker `i` is pinned with `os.sched_setaffinity` to one logical CPU on its own physical core |
| Repetitions | 5 per configuration, interleaved: each repetition runs all 8 configurations in turn, so changes in node load hit every configuration alike |
| Smoke test | job 42385, 4 workers, 2,000 scenarios, 1 repetition |

Every one of the 120 runs gave the same result checksums (`lost_trips = 3517871057`, `extra_delay_min = 115399336595.0`), so pinning and chunk size do not change the results.

What was recorded (per run in `docs/timings/chunk_experiment/runs.csv`; the per-chunk file, 47,600 rows and 3.4 MB, stays on the cluster in `~pc39/OSPC_Final_Project/results/chunk_experiment/chunks.csv`):

- `compute_s`: time from submitting the first chunk to collecting the last one (pool start-up excluded, reported separately).
- `busy_mean_s`: mean time a worker spends inside chunks. `compute_s - busy_mean_s` is the mean idle time per worker.
- `tail_s`: time between the first worker going idle for good and the last chunk finishing.
- `cores_shared_by_2plus_workers`: physical cores on which two or more workers ran (read from `/proc/self/stat` at chunk start and end).
- `workers_that_moved_cpu`: workers whose logical CPU changed during the run.

Summary table: `docs/timings/chunk_experiment/summary.csv`, produced by `scripts/analyze_chunk_experiment.py`. The jobs write to `results/chunk_experiment/`, which git ignores, so the files above are archived copies.

**Caveat on node load.** `haskell` was shared with other users during the sweep. The 1-minute load average was 15 at the start, 40 to 100 during the 8-worker job and 95 to 130 during the 16- and 32-worker jobs. Comparisons between configurations within one worker count are fair because the runs were interleaved. Absolute times, and comparisons with the November runs, are affected by this load.

## 2. Results

![Compute time against chunks per worker, pinned and unpinned](plots/chunk_experiment_compute_s.png)

Median compute time over 5 repetitions (seconds):

| Workers | Chunks/worker | Unpinned | Pinned | Pinned speedup | Unpinned tail | Pinned tail | Cores shared (unpinned) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 1 | 106.97 | 82.46 | 1.30x | 28.76 | 1.84 | 2 |
| 8 | 4 | 104.62 | 85.89 | 1.22x | 8.19 | 5.69 | 1 |
| 8 | 16 | 94.83 | 78.98 | 1.20x | 4.88 | 2.80 | 1 |
| 8 | 64 | 91.84 | 82.08 | 1.12x | 1.20 | 1.17 | 1 |
| 16 | 1 | 61.44 | 44.33 | 1.39x | 20.72 | 2.70 | 8 |
| 16 | 4 | 60.74 | 44.02 | 1.38x | 12.29 | 2.68 | 7 |
| 16 | 16 | 56.91 | 42.91 | 1.33x | 2.45 | 1.83 | 6 |
| 16 | 64 | 56.15 | 42.08 | 1.33x | 0.69 | 0.58 | 6 |
| 32 | 1 | 32.74 | 25.21 | 1.30x | 11.53 | 2.14 | 11 |
| 32 | 4 | 30.61 | 25.18 | 1.22x | 5.11 | 2.00 | 9 |
| 32 | 16 | 30.19 | 24.45 | 1.23x | 1.35 | 1.26 | 11 |
| 32 | 64 | 27.93 | 23.98 | 1.16x | 0.36 | 0.33 | 9 |

Pinned workers shared no physical core in any run.

![Compute time split into busy and idle time per worker](plots/chunk_experiment_busy_idle.png)

## 3. Interpretation

**Pinning is the larger effect.** Pinned runs were faster in all 12 configurations, by 1.12x to 1.39x. Most of the gain comes from busy time: at 16 workers and 64 chunks, mean busy time per worker is 55.79 s unpinned and 41.70 s pinned, with almost no idle time in either case. So the same chunks take longer to compute when the workers are not pinned. Without pinning, Linux put two workers on the two hyperthreads of one physical core (6 to 11 shared cores at 16 and 32 workers) while other cores in the allocation were free, and many workers moved between CPUs during a run (median 6 to 7 of 8, 9 to 12 of 16, 12 to 16 of 32). Two workers on one core share its execution units and caches, so each runs slower. MPI ranks are pinned by `srun`, which is consistent with MPI not showing this drop.

**Chunk size fixes the tail, mostly for unpinned workers.** With one chunk per worker and no pinning, the last worker finished 11 to 29 s after the first one went idle. At 64 chunks per worker the tail is under 1.2 s in every case. With pinning, the tail is small at every chunk size (1.2 to 5.7 s at 8 workers, under 2.7 s at 16 and 32), because pinned workers run at the same speed and our scenarios cost about the same. More chunks did not add measurable overhead: 64 chunks per worker was faster than the default 4 in all six pinned and unpinned comparisons.

**Both hypotheses are supported, with different weight.** Tail imbalance explains part of the loss in the current default (4 chunks per worker): about 8 to 12 s of idle tail at 8 and 16 workers. Unpinned workers sharing cores explains more, through slower computation on every worker.

**Effect on the default configuration.** Moving from the current default (4 chunks, unpinned) to 64 chunks pinned:

| Workers | Default (s) | 64 chunks, pinned (s) | Speedup |
|---:|---:|---:|---:|
| 8 | 104.62 | 82.08 | 1.27x |
| 16 | 60.74 | 42.08 | 1.44x |
| 32 | 30.61 | 23.98 | 1.28x |

Relative to the 8-worker run of the same configuration, pinned 64-chunk runs scale to 16 workers at 97.5% efficiency and to 32 workers at 85.6%. Unpinned 4-chunk runs reach 86.1% and 85.5%. Even pinned, per-worker busy time at 32 workers (23.8 s) is 17% above a quarter of the 8-worker value (20.4 s). We cannot separate the causes of that from this data: shared memory bandwidth and L3 cache, lower clock speed with more active cores, and the other jobs on the node are all possible.

## 4. Limitations

- Node load from other users was high (up to 130) for most of the sweep. The pinned versus unpinned comparison holds because runs were interleaved, but absolute times should not be compared with the November strong-scaling numbers without rerunning those under the same conditions.
- Core sharing and CPU changes are sampled at the start and end of each chunk, not continuously, so they undercount short migrations.
- The overhead of the instrumentation itself was not measured separately. It adds two timestamps and two `/proc/self/stat` reads per chunk; at 64 chunks per worker and 32 workers this is 4,096 reads per run.
- Python kernel only; the NumPy kernel was not tested.

## 5. Recommendation

Use 64 chunks per worker and pinned workers (`--chunks-per-worker 64 --pin`) for the final multiprocessing strong-scaling sweep, and run it with the MPI sweep in the same conditions, as planned in the experiment matrix.

## 6. Reproduce

```bash
# smoke test
sbatch --nodelist=haskell --cpus-per-task=8 slurm/chunk_experiment.sh 4 2000 1 results/chunk_pilot
# full sweep (32 workers need all 64 CPUs of the per-user limit)
sbatch --nodelist=haskell --cpus-per-task=16 slurm/chunk_experiment.sh 8 100000 5 results/chunk_experiment
sbatch --nodelist=haskell --cpus-per-task=32 slurm/chunk_experiment.sh 16 100000 5 results/chunk_experiment
sbatch --nodelist=haskell --cpus-per-task=64 slurm/chunk_experiment.sh 32 100000 5 results/chunk_experiment
# tables and plots
python scripts/analyze_chunk_experiment.py
# or, from the archived copies
python scripts/analyze_chunk_experiment.py --runs docs/timings/chunk_experiment/runs.csv --out docs/timings/chunk_experiment
```
