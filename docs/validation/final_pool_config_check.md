# Final pool configuration: equivalence regression (8 Dec 2026)

Task: Archive chunk evidence and validate final pool configuration (Antoni Gendra).

## Why this check

The earlier equivalence evidence ([final_equivalence_check.md](final_equivalence_check.md), jobs 42344, 42347, 42348) ran the pool with its default settings: no CPU pinning. The final paired MPI and multiprocessing campaign ([../paired_mpi_multiprocessing_results.md](../paired_mpi_multiprocessing_results.md)) ran the pool with `--pin-workers` and 4 chunks per worker. This check runs the same comparison against sequential Python with those exact pool settings, on the final integrated code.

It is a correctness check only. It uses 500 scenarios and its timings are not performance results.

## Setup

| Item | Value |
|---|---|
| Code | `main` at `a5cf4c7` with `--pin-workers` and `--chunks-per-worker` added to `scripts/check_equivalence.py` (the same options are on `main` since `a8ed2a7`); `src/parallel.py` is identical to the final campaign's |
| Script | `slurm/check_final_pool_config.sh` -> `scripts/check_equivalence.py --pin-workers --chunks-per-worker 4` |
| Node | `haskell` (`--nodelist=haskell`), node load 11.1 and 11.4 at job start |
| Allocation | job 43856: 32 CPUs for 1, 2, 4, 8, 16 workers; job 43857: 64 CPUs for 32 workers. 2 logical CPUs per worker, so every worker has a whole physical core (no oversubscription) |
| Workload | 500 scenarios, seed 42, Python kernel, Madrid Cercanías data (60 stations) |
| Pool settings | 4 chunks per worker, `--pin-workers` (each worker pinned to both logical CPUs of its own physical core), as in `scripts/run_paired_comparison.py` |

## Rules

- `scenario`, `n_disruptions`, `n_blocked`, `disconnected_pairs`, `lost_trips`: exactly equal.
- `extra_delay_min`: relative 1e-9, absolute 1e-6 passenger-minutes. Each scenario runs the same operations in the same order whatever the worker count, so values should be bit-identical; the tolerance would only absorb a different floating-point summation order.
- Affinity: read from each run's `summary.json` and printed in the log; every worker had exactly 2 logical CPUs and no logical CPU appeared in two workers.
- The script exits with code 1 on any disagreement.

## Results

| Slurm job | CPUs | Workers | Result | Exit |
|---|---:|---|---|---:|
| 43856 | 32 | 1, 2, 4, 8, 16 | PASS, bit-identical, affinity OK | 0 |
| 43857 | 64 | 32 | PASS, bit-identical, affinity OK | 0 |

Logs: [check_final_pool_43856.out](check_final_pool_43856.out), [check_final_pool_43857.out](check_final_pool_43857.out).

Recorded worker affinity at 32 workers: logical CPU pairs 37+293 up to 68+324, 32 distinct physical cores with both hyperthreads each and no CPU shared between workers. The smaller worker counts used the first cores of the same list.

The final pool configuration gives exactly the same scenario results as sequential Python for 1 to 32 workers.

## Not covered here

- 64 workers: `--pin-workers` needs one physical core per worker, so 64 workers would need 128 CPUs, above the 64-CPU per-user limit; the final 64-worker run used `--pin` instead. Its correctness evidence is the default-pool check with 64 workers (job 42347) and the hyperthreading smoke test ([../hyperthreading_64_smoke.md](../hyperthreading_64_smoke.md)). A 64-worker `--pin` check with this script on `main` at `918422c` (jobs 43896 to 43899, 8 Dec, node load about 60) did not get past pool start-up: spawned workers failed with `FileNotFoundError` while rebuilding a multiprocessing semaphore (`SemLock._rebuild`) and the pool kept replacing them, also without pinning, so the jobs were cancelled. The failure happened during semaphore reconstruction at pool start-up. The pool starts its workers with the `spawn` method, and each new worker reopens the pool's shared semaphores (the start-up barrier and the worker counter) by name from `/dev/shm`. Deleting those files from outside while a pool starts reproduces the same error and the endless replacement of workers (tested locally, 8 Dec). This shows one possible mechanism; the actual cause on the cluster was not established. `sacct` shows that the four check jobs did not overlap: each was cancelled before the next one started (43896 17:17:43-17:18:57, 43897 17:19:17-17:19:38, 43898 17:20:40-17:21:18, 43899 17:21:58-17:22:27, CET). The same account's JupyterHub session (job 43895, 17:17:37-17:21:22) ran on `haskell` during the first three, so a clean-up of that account's `/dev/shm` files when a job or session of the account ended remains a possible trigger, but it does not explain job 43899, which started after the session had ended. Helen's 64-worker jobs (43864, 43865) were not affected. A rerun on 9 Dec (job 44139, 64 workers, `--pin`, 18:02-18:03 CET) was the only job of the account on `haskell`, with the JupyterHub session on another node, and failed the same way within a minute (188 `FileNotFoundError` tracebacks; cancelled). Overlapping jobs or sessions therefore do not explain it; the failure reproduces for a 64-worker pool from this account, while 32 workers pass. What this check does and does not show: earlier checks of the unpinned 64-worker pool (jobs 42347 and 42437) and of MPI with 64 ranks (job 43864) passed, and the final pinned pool passed for 1 to 32 workers (jobs 43856, 43857). The later pinned 64-worker check failed to start; it is not a demonstrated output mismatch, but it also gives no direct evidence for the exact pinned 64-worker pool configuration.

  **Rerun on 14 Dec 2026 (job 46037).** Exact command: `sbatch --nodelist=haskell --cpus-per-task=64 --export=ALL,PIN=--pin slurm/check_final_pool_config.sh 500 64`, from account pc49 at commit `09cb603` (500 scenarios, seed 42, Python kernel, 4 chunks per worker, `--pin`). The account's JupyterHub session was stopped when the job was submitted (it runs on another node, `julia`), and the node load was 47.96 at the start. The sequential reference run completed (3.0 s). The 64-worker pool again failed at start-up: from the first spawned workers on, 555 worker start attempts failed with `FileNotFoundError` in `SemLock._rebuild`, and the pool kept replacing them. The workers that did start waited at the start-up barrier until its 120 s timeout, so `_ping` raised `BrokenBarrierError` in `run_parallel` (`src/parallel.py`, line 301). The job ended `FAILED` (exit code 1) after 2 min 21 s (15:43:12-15:45:33 CET) without producing results, so no outputs were compared. What it adds: the failure reproduces from a second account (pc49) with no JupyterHub session competing for the allocation, so neither explains it; the barrier timeout is a consequence of workers failing to start, not its cause. The trigger remains unresolved, and the exact pinned 64-worker configuration still has no direct equivalence evidence. Log: [check_final_pool_46037.out](check_final_pool_46037.out).
- NumPy kernel: covered by jobs 42348 and 42962 ([numpy_equiv_42962.out](numpy_equiv_42962.out)).
- Job 42999 (an equivalence check run from another team member's cluster account): its log is not in this account, so its owner should add it to `docs/validation/` if it is kept.

## Reproduce

From the repository root on the cluster:

    sbatch --nodelist=haskell --cpus-per-task=32 slurm/check_final_pool_config.sh 500 1 2 4 8 16
    sbatch --nodelist=haskell --cpus-per-task=64 slurm/check_final_pool_config.sh 500 32

The 64-CPU job needs the whole per-user limit, so it only starts with no JupyterHub session open.

## AI use

The script changes and this document were written with assistance from Claude (Anthropic). Results were copied from the Slurm logs above and checked against them.
