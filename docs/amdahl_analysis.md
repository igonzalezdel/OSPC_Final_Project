# Final Scaling, Overhead and Amdahl Analysis

**Summary.** On 110,000 scenarios with one physical core per worker, both the multiprocessing pool and MPI reach a compute speedup of about 30.2x at 32 workers (94% efficiency). An Amdahl fit gives a serial fraction of about 0.2% for the compute phase. Counting pool start-up, the pool's fraction rises to 0.44%, and start-up is the cost that grows with more workers: 1.47 s at 32 workers and 2.83 s at 64. Running 64 workers on the same 32 cores (two hardware threads per core) reaches 37.1x, well below the 57x Amdahl predicts for 64 real cores, because hardware threads share a core. With the NumPy kernel, start-up becomes 45% of the run at 32 workers, so NumPy stops scaling well after 4 workers.

The results are reproduced using `scripts/analyze_amdahl.py` and `scripts/plot_weak_scaling.py`, which read the archived timing CSVs in `docs/timings/`.

## 1. Data used

| Input | File | Jobs | Notes |
|---|---|---|---|
| Sequential baseline | `timings/final_sequential_validation.csv` | 43417 | 110,000 scenarios, 5 reps, haskell, commit `9e6ff7e`. Median compute 658.2329 s, median elapsed 658.4974 s |
| Pool and MPI, 1-32 workers | `timings/paired_campaign_repetitions.csv` | 43421-43517 | Helen's paired campaign, commit `fa71080`, Python kernel, 5 reps per implementation, pool and MPI alternated inside one job |
| Pool and MPI, 64 workers | same file | 43865 | commit `8840ac8`, 64 logical CPUs on 32 physical cores, node load 46-86 |
| NumPy kernel, 1-32 workers | `timings/final_numpy_scaling_v2.csv` | 43173-43178 | commit `ac1cfd9`, 5 reps, haskell |
| Weak scaling (unpinned) | `timings/weak_scaling_haskell.csv` | 41002-41007 | 3,125 scenarios per worker, commit `c94f5a1` |
| Weak scaling (pinned) | `timings/weak_scaling_pinned_haskell.csv` | 44150-44155 | 3,125 scenarios per worker, commit `e363f47` |
| Pilot (cross-check only) | `timings/strong_scaling_haskell.csv` | Nov 16 jobs | 100,000 scenarios, commit `05edb4e`, workers **not** pinned |

**Denominators.** Compute speedups use the sequential median compute (658.2329 s). Elapsed speedups use the sequential median elapsed (658.4974 s). These match Helen's corrected `paired_campaign_summary.csv` (commit `8840ac8`) to four decimals.

The older sequential job 42954 (672.63 s median, higher node load) is not used here because 43417 ran under lower load. It stays in the repository as a separate successful run.

**Pool configuration actually used.** For 1-32 workers the pool ran with `--pin-workers` (one physical core per worker); at 64 workers each worker was pinned to one logical CPU (`--pin`). All runs used the default 4 chunks per worker. Toni's Experiment E recommended 64 chunks per worker; the final runs did not use that setting, and this analysis does not claim they did.

**Cores.** Efficiency and cost are per physical core. The Amdahl and Karp-Flatt models assume one processor per worker, so they are fitted to the 1-32 runs only; the 64-worker run is compared with them separately.

## 2. Strong scaling and the Amdahl fit

![Speedup and Amdahl fit](plots/amdahl_speedup_fit.png)

Amdahl's law, `S(p) = 1 / (f + (1 - f) / p)`, was fitted to the six median speedups from 1 to 32 workers of each series by least squares (`scipy.optimize.curve_fit`).

| Series | Fitted serial fraction f | Std. error | Max speedup 1/f | Amdahl prediction, 64 cores | Measured, 64 workers on 32 cores |
|---|---:|---:|---:|---:|---:|
| Pool, compute | 0.192% | 0.005% | 520x | 57.1x | 37.1x |
| Pool, elapsed (incl. start-up) | 0.435% | 0.011% | 230x | 50.2x | 31.8x |
| MPI, compute | 0.199% | 0.014% | 502x | 56.9x | 36.6x |
| MPI, elapsed (excl. `srun`) | 0.228% | 0.014% | 439x | 56.0x | 36.2x |

| Workers | Pool compute speedup | Pool elapsed speedup | MPI compute speedup | Pool compute efficiency | Pool spread (max-min)/median |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.99x | 0.99x | 0.99x | 99.5% | 2.5% |
| 2 | 1.98x | 1.98x | 1.98x | 99.0% | 4.7% |
| 4 | 3.93x | 3.93x | 3.85x | 98.3% | 3.2% |
| 8 | 7.82x | 7.77x | 7.79x | 97.7% | 1.9% |
| 16 | 15.52x | 15.21x | 15.31x | 97.0% | 3.8% |
| 32 | 30.21x | 28.14x | 30.20x | 94.4% | 1.5% |
| 64 (32 cores) | 37.05x | 31.76x | 36.59x | 115.8% per core, 57.9% per worker | 4.9% |

What this shows:

- Pool and MPI compute curves are almost on top of each other. The parallel part of the work is the same in both, so how the work is distributed matters less than the per-process start-up cost.
- **64 workers.** Amdahl predicts 57x if the 64 workers had 64 real cores. They had 32, two hardware threads each, and reached 37.1x: 1.23x more than 32 workers on the same cores. The gap from 57x is not serial code. It is the limit of hardware threads, which share one core's execution units. Amdahl's law does not model that, which is why the 64-worker point is kept out of the fit. Section 10 has more detail.

## 3. Karp-Flatt metric

![Karp-Flatt metric](plots/amdahl_karp_flatt.png)

`e(p) = (p / S(p) - 1) / (p - 1)` gives the serial fraction implied by each measured point. It is not computed for 64 workers, because the formula assumes p processors and that run had 32.

| Workers | Pool compute | Pool elapsed | MPI compute |
|---:|---:|---:|---:|
| 2 | 1.02% | 1.06% | 0.90% |
| 4 | 0.56% | 0.62% | 1.34% |
| 8 | 0.34% | 0.42% | 0.38% |
| 16 | 0.21% | 0.35% | 0.30% |
| 32 | 0.19% | 0.44% | 0.19% |

- **For compute, e falls as p grows.** A true fixed serial fraction would give a flat line. The fall means the main loss is not a serial section. It is a roughly fixed amount of extra time per run (about 3.5 s at 1 worker, see section 4), which is a smaller share of the ideal time as p grows.
- **For pool elapsed, e rises again at 32 (0.35% to 0.44%).** This is pool start-up growing with the number of workers. It is the one overhead that gets worse with more workers.
- **MPI at 4 ranks (1.34%)** is a single outlier: that configuration had the highest node load of the campaign (median 21.8) and the widest MPI spread (7.4%). It is kept, not removed.

## 4. Where the lost time goes

![Overhead breakdown](plots/amdahl_overhead.png)

For the pool, time lost against perfect scaling (`T_seq / p`) splits into two measured parts:

| Workers | Compute above ideal (s) | Pool start-up (s) | Total lost, % of elapsed |
|---:|---:|---:|---:|
| 1 | 3.47 | 0.11 | 0.5% |
| 2 | 3.35 | 0.15 | 1.1% |
| 4 | 2.77 | 0.23 | 1.8% |
| 8 | 1.94 | 0.40 | 2.8% |
| 16 | 1.27 | 0.75 | 4.7% |
| 32 | 1.22 | 1.47 | 11.5% |

- **Pool start-up grows linearly with workers:** a straight-line fit to 1-32 workers gives 0.053 s + 0.044 s per worker. At 32 workers it is 1.47 s, 6.3% of the 23.4 s run. The fit predicted 2.88 s at 64 workers; job 43865 measured 2.83 s, 13.7% of the run. The model held for a point it was not fitted to.
- **Compute above ideal** is 3.47 s with one worker: the pool's compute phase is 0.5% slower than the sequential program for the same work. This cost shrinks with p, as a per-scenario cost would. At 16 and 32 workers it stops shrinking (1.27 s, 1.22 s). One plausible cause, **not tested**, is the tail of the run: with 4 chunks per worker, the last chunks finish at different times and some workers wait. MPI's rank imbalance, which grows from 3.1% at 8 ranks to 6.5% at 32, is consistent with that.
- **MPI.** Communication is under 0.01 s in every configuration. The `srun` launcher adds time outside MPI's internal timer: median 2.5 s at 1 rank and 11.9 s at 32 ranks. For a run this length that launcher cost is larger than the pool's start-up.

## 5. Comparison with the profiling estimate

`docs/serial_fraction_estimate.md` estimated 0.54% from the sequential profile, by treating loading, scenario generation and writing as serial. The fitted compute fraction here is 0.19%, lower than that profile estimate. The difference is expected: `src/parallel.py` builds each scenario inside the worker (`build_scenario` in `_run_chunk_rows`), so scenario generation, the largest of those three parts (3.13 s), is parallel, not serial. Only loading (about 0.002 s) and writing (about 0.15 s) stay serial, 0.02% of the run. The rest of the measured loss is overhead added by running in parallel, not serial code.

The same document reported 75% efficiency at 32 workers on the November pilot. The final campaign reaches 94%. Section 6 explains most of that gap.

## 6. Cross-check: pinned vs unpinned workers

The pilot (16 Nov, 100,000 scenarios, no pinning) and the final campaign (110,000 scenarios, pinned) use different workloads, so they are compared per 1,000 scenarios of elapsed time:

| Workers | Pilot, unpinned (ms / 1,000 sc.) | Final, pinned (ms / 1,000 sc.) | Pinned faster by | Pilot efficiency vs its pool(1) |
|---:|---:|---:|---:|---:|
| 1 | 5,906 | 6,018 | 0.98x | 100% |
| 2 | 2,968 | 3,025 | 0.98x | 99% |
| 4 | 1,492 | 1,524 | 0.98x | 99% |
| 8 | 921 | 770 | 1.19x | 80% |
| 16 | 476 | 394 | 1.21x | 77% |
| 32 | 247 | 213 | 1.16x | 75% |

Up to 4 workers the two runs agree within 2%. From 8 workers on, the pinned runs are 16-21% faster, and the pilot's efficiency drop appears at exactly that point. This matches Toni's Experiment E (`chunk_affinity_experiment.md`), which measured 1.12-1.39x from pinning and traced the 4-to-8 drop to two workers sharing one core's hyperthreads. The two campaigns also differ in commit and node load, so this is supporting evidence, not a controlled test.

## 7. NumPy kernel

From `final_numpy_scaling_v2.csv` (pool, 110,000 scenarios):

| Workers | Elapsed (s) | Pool start-up (s) | Start-up share | Speedup vs NumPy pool(1) | Speedup vs Python sequential |
|---:|---:|---:|---:|---:|---:|
| 1 | 33.25 | 0.10 | 0.3% | 1.00x | 19.8x |
| 2 | 16.87 | 0.10 | 0.6% | 1.97x | 39.0x |
| 4 | 8.63 | 0.17 | 2.0% | 3.85x | 76.3x |
| 8 | 6.09 | 0.34 | 5.6% | 5.46x | 108.2x |
| 16 | 3.69 | 0.67 | 18.3% | 9.01x | 178.4x |
| 32 | 3.02 | 1.35 | 44.9% | 11.03x | 218.4x |

An Amdahl fit to the NumPy pool-relative speedups gives **f = 5.9%** (std. error 0.24%), 30 times the Python kernel's. The start-up cost is the same in absolute terms (about 0.04 s per worker); NumPy only makes the useful work 20x shorter, so the fixed cost becomes a large share. This is Amdahl's law in practice: speeding up the parallel part raises the weight of what is left.

The NumPy runs used a different commit (`ac1cfd9`) and were run on a different day from the Python baseline, so the 218x figure crosses sessions. Section 4 of `numpy_scaling.md` also shows compute scaling worse than ideal between 4 and 8 workers: it still falls in absolute time, but reaches 5.62 s against an ideal 4.13 s; those NumPy runs were not pinned.

## 8. Weak scaling
Both weak-scaling campaigns used the Python kernel with 3,125 scenarios per worker and five repetitions per configuration. The original campaign was conducted without CPU pinning on 30 November, and the experiment was repeated with pinned workers on 9 December.

| Workers | Unpinned elapsed (s) | Pinned elapsed (s) | Unpinned efficiency | Pinned efficiency |
|---:|---:|---:|---:|---:|
| 1 | 18.92 | 19.93 | 100.0% | 100.0% |
| 2 | 18.98 | 19.94 | 99.7% | 100.0% |
| 4 | 23.43 | 19.71 | 80.7% | 101.1% |
| 8 | 24.20 | 20.00 | 78.2% | 99.6% |
| 16 | 24.07 | 20.37 | 78.6% | 97.8% |
| 32 | 25.06 | 21.68 | 75.5% | 91.9% |

In the original campaign, most of the efficiency loss occurred between 2 and 4 workers. With pinning, elapsed time remains close to 20 s up to 8 workers, and efficiency at 32 workers increases from 75.5% to 91.9%.

This supports the CPU-affinity explanation discussed in Section 6 and investigated in Experiment E. However, the campaigns differ in code version, date and node load, so the improvement cannot be attributed entirely to pinning.

Pool start-up still grows with the number of workers, from 0.13 s at one worker to 1.52 s at 32 workers. This is consistent with the increasing overhead observed in the strong-scaling analysis.

The full experimental setup, timing ranges and limitations are documented in [weak_scaling.md](weak_scaling.md).

## 9. Resource cost

Allocated core-seconds = physical cores × elapsed time, against 658.5 core-seconds for the sequential run:

| Configuration | Elapsed | Core-seconds | vs sequential |
|---|---:|---:|---:|
| Python, sequential | 658.5 s | 658 | 1.00x |
| Python pool, 8 workers | 84.8 s | 678 | 1.03x |
| Python pool, 32 workers | 23.4 s | 749 | 1.14x |
| Python pool, 64 workers on 32 cores | 20.7 s | 663 | 1.01x |
| NumPy pool, 1 worker | 33.2 s | 33 | 0.05x |
| NumPy pool, 4 workers | 8.6 s | 35 | 0.05x |
| NumPy pool, 32 workers | 3.0 s | 96 | 0.15x |

- With the Python kernel, going from 1 to 32 cores cuts the wait from 11 minutes to 23 seconds for 14% more CPU time. Using both hardware threads of those 32 cores (64 workers) is faster still (20.7 s) and costs about the same core time as the sequential run, because the extra threads come with cores already allocated.
- NumPy on one core is both faster than 16 Python workers and 20x cheaper. Past 4 NumPy workers the extra cores mostly pay for start-up: 32 workers is 2.9x faster than 4 but costs 2.8x the core-seconds.
## 9a. When to use a laptop instead of the cluster

The brief asks when this workload belongs on a laptop (section 3.5) but requires every reported measurement to come from the cluster (section 4). So this answer uses cluster runs at the core counts a laptop has; no laptop was timed. It assumes a laptop core is about as fast as a cluster core, which was not measured.

| Setup | Cluster measurement | Elapsed |
|---|---|---:|
| Python kernel, 1 core | sequential, job 43417 | 658.5 s (11 min) |
| Python kernel, 8 cores | pool, paired campaign | 84.8 s |
| NumPy kernel, 1 core | pool(1), job 43173 | 33.2 s |
| NumPy kernel, 8 cores | pool, NumPy v2 sweep | 6.1 s |

- **Laptop is enough** for one run of this network with the NumPy kernel: half a minute on a single core and about 6 s on 8 cores. Past 8 cores, start-up eats most of the gain (section 7).
- **Laptop is borderline** with the Python kernel: 11 minutes on one core, about 1.5 minutes on 8 cores if the laptop's cores are free and pinned as in section 6.
- **Cluster is needed** for the Python kernel at 32 cores (23 s), for repeated studies (each sensitivity analysis repeats the 110,000 scenarios), and for larger networks: Floyd-Warshall work grows with the cube of the number of stations, so twice the stations means about 8 times the work.

## 10. 64 workers (hardware threads)

Job 43865 ran 64 pool workers and 64 MPI ranks on 64 logical CPUs, which are the 32 physical cores used above with two hardware threads each (`paired_mpi_multiprocessing_results.md`, section 4.1a). Correctness at 64 was checked before timing for MPI (job 43864, bit-identical to sequential). For the pool, job 42437 was bit-identical to sequential, but it validated the earlier unpinned 64-worker pool, not the pinned (`--pin`) pool used in job 43865. The exact pinned 64-worker pool has no direct equivalence evidence: its checks (jobs 43896 to 43899 and 46037) failed at pool start-up without comparing outputs, see [validation/final_pool_config_check.md](validation/final_pool_config_check.md).

| | 32 workers | 64 workers | Change |
|---|---:|---:|---:|
| Pool compute | 21.79 s | 17.77 s | 1.23x faster |
| MPI compute | 21.79 s | 17.99 s | 1.21x faster |
| Pool start-up | 1.47 s | 2.83 s | 1.92x longer |
| Pool elapsed | 23.40 s | 20.73 s | 1.13x faster |

- Hardware threads add about 23% compute throughput on this workload. Each worker runs slower when it shares a core, but the two threads together get more done than one.
- Start-up nearly doubles, so a third of the compute gain is lost to it in elapsed time.
- Node load before these runs was 46-86, against at most 31 in the 1-32-worker jobs. The 64-worker gain may be underestimated.
- The 4-to-8 drop in the November pilot and the 64-worker result have the same cause from opposite sides: two workers on one core. Unplanned in the pilot, it made 8 workers slower than expected. Planned at 64, with every core already busy, it adds throughput.

## 11. Limitations

- The node was shared; median node load varied from about 3 to 27 across configurations. All repetitions are kept.
- Sequential baseline (job 43417), paired campaign and NumPy sweep ran in separate jobs, on different days and commits. Medians are compared, not individual runs.
- Each configuration in the paired campaign ran its 5 repetitions back to back in one job, alternating pool and MPI.
- One dataset, one seed and one workload size. Results should not be generalised to larger networks.
- The pinned weak-scaling campaign provides further evidence of the importance of CPU affinity. However, differences in code versions and node loads limit direct causal comparisons between the two campaigns.

## Reproduce

From the repository root:

```bash
python scripts/analyze_amdahl.py
python scripts/plot_weak_scaling.py docs/timings/weak_scaling_pinned_haskell.csv --out-dir docs/plots/weak_pinned
```

The first command regenerates `timings/amdahl_summary.csv`, `timings/amdahl_fits.csv`, `timings/amdahl_crosscheck.csv`, `timings/amdahl_numpy_weak.csv`, and the three `plots/amdahl_*.png` figures.

The second command regenerates the pinned weak-scaling plot and summary table separately.

Both commands were successfully verified during the final HPC fresh-clone check ([job 44723](validation/fresh_clone_44723.out)).

## AI USE AND REFERENCES

We used ChatGPT (OpenAI, https://chatgpt.com) as a supporting tool when updating the weak-scaling analysis.

The prompts used include requests for guidance on incorporating the new experimental data into the existing analysis, help with verifying efficiency calculations, and feedback on our interpretation of the differences between pinned and unpinned configurations.

The experimental results were obtained by our team on the HPC cluster. The analysis is based on our measurements and the timing data stored in the repository.

**References**

- Matteo Turilli, *Operating Systems and Parallel Computing Group Assignment: Parallel Data Analytics on the HPC Cluster*.
- [Sequential profiling and serial fraction estimate](serial_fraction_estimate.md)
- [Final sequential baseline](timings/final_sequential_validation.csv)
- [Paired MPI and multiprocessing comparison](paired_mpi_multiprocessing_results.md)
- [NumPy scaling analysis](numpy_scaling.md)
- [Weak-scaling analysis](weak_scaling.md)
- [Unpinned weak-scaling data](timings/weak_scaling_haskell.csv)
- [Pinned weak-scaling data](timings/weak_scaling_pinned_haskell.csv)
- [Experiment E: Chunk size and CPU affinity](chunk_affinity_experiment.md)

