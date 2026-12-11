# 64 workers on 64 logical CPUs: smoke test (4 Dec 2026)

Task: adapt the benchmark scripts to the hyperthreading configuration the professor asked for (64 workers on 64 logical CPUs) and check that it works. This is a smoke test only. It does not repeat the strong-scaling experiments and is not a performance result.

## Script changes

| File | Change |
|---|---|
| `slurm/benchmark.sh` | New optional 7th argument `cpus_per_worker`: `2` (default, one physical core per worker, unchanged behaviour) or `1` (one worker per logical CPU). With `1` it passes `--allow-hyperthreads` to `run_benchmark.py`. |
| `scripts/run_benchmark.py` | New flag `--allow-hyperthreads`. Without it, a run with more workers than physical cores is still rejected. With it, that run is allowed. Any run with more workers than logical CPUs is always rejected. |

The CSV columns do not change. A hyperthreaded run is visible in the existing `cpus` and `physical_cores` columns (64 workers, 64 CPUs, 32 cores).

## Smoke test

    sbatch --nodelist=haskell --cpus-per-task=64 slurm/benchmark.sh multiprocessing 64 2000 1 results/timings/ht64_smoke_20261204.csv python 1

Job 42415. Result row (file `ht64_smoke_20261204.csv` in this folder):

| workers | node | cpus | physical_cores | elapsed (s) | node load 1m |
|---|---|---|---|---|---|
| 64 | haskell | 64 | 32 | 3.36 | 84.6 |

`validate_timings.py`: 1 row, 1 configuration, `OK: timing CSV is valid`.

## Correctness check

`scripts/check_equivalence.py --scenarios 500 --workers 64` in a 64-CPU job on `haskell` (job 42437, log `ht64_equiv_42437.out` in this folder):

    PASS  workers=64  (500 scenarios, bit-identical)
    RESULT: all worker counts match the sequential run

So the 64-worker configuration gives the same scenario results as the sequential program.

## What this does not show

- No speedup or efficiency for 64 workers: 2,000 scenarios and 1 repetition only test that the configuration runs, and the node load was 84.6.
- In the correctness job, starting the 64-worker pool took 16.8 s (500 scenarios). This was measured once, on a busy node, and is not yet explained. The final 64-worker runs should check `pool_startup_s`.
- Workers are not pinned to individual logical CPUs; that belongs to the CPU-affinity task.

A first attempt at the correctness job (42416) failed before running Python because `sbatch --wrap` runs `sh`, which cannot load the module. Wrapping the command in `bash -c` fixed it.

## AI use

I wrote this report with support from Claude (Anthropic), which helped with the script changes for 64 workers and drafted the text. I ran the smoke and correctness jobs on the cluster, and the results were copied from their Slurm logs and checked against them.
