# Final equivalence check: sequential vs multiprocessing pool

Task: Save final Python-pool HPC equivalence evidence (Antoni Gendra).
Run on 4 Dec 2026 on `haskell`, code at commit `af5d46a` (latest `main`).

## What was checked
`scripts/check_equivalence.py` runs the sequential simulation once and the
multiprocessing driver once per worker count, with the same dataset
(Madrid Cercanías, 60 stations), seed 42 and 500 scenarios, then compares every
scenario:

- `n_disruptions`, `n_blocked`, `disconnected_pairs`, `lost_trips`: exact equality.
- `extra_delay_min`: relative 1e-9, absolute 1e-6 passenger-minutes. Each scenario
  runs the same operations in the same order whatever the worker count, so the
  values should be bit-identical. The tolerance only allows for a different
  floating-point summation order.

The script exits with code 1 on any disagreement.

## Results

| Slurm job | Kernel | Workers | CPUs | Result | Log |
|---|---|---|---|---|---|
| 42344 | python | 1, 2, 4, 8, 16, 32 | 8 | PASS, bit-identical, exit 0 | [check_equivalence_42344.out](check_equivalence_42344.out) |
| 42347 | python | 64 | 62 | PASS, bit-identical, exit 0 | [check_equivalence_42347.out](check_equivalence_42347.out) |
| 42348 | numpy | 1, 2, 4, 8, 16, 32 | 8 | PASS, bit-identical, exit 0 | [check_equivalence_42348.out](check_equivalence_42348.out) |

Every configuration matched the sequential Python run bit for bit, including
the NumPy kernel. No tolerance was needed.

## Notes
- This is a correctness check, not a timing run. Workers share fewer physical
  cores than their number (the driver prints a warning), so the times in the
  logs say nothing about speedup.
- The 64-worker job used 62 CPUs: the per-user limit is 64 CPUs and the
  JupyterHub session held 2. 64 workers on 62 logical CPUs is still a valid
  correctness test.
- `slurm/check_equivalence.sh` now takes the kernel and the worker counts as
  arguments (`sbatch slurm/check_equivalence.sh [scenarios] [kernel] [workers...]`),
  as the experiment matrix requested for the NumPy check.
- The NumPy check here covers the pool with the NumPy kernel. The NumPy and MPI
  benchmark owners keep their own equivalence logs within their tasks.
- Earlier evidence: job 29803 (14 Nov 2026, 1-32 workers, all PASS) and the
  professor's fresh-clone run at the 17 Nov review.

## Reproduce
From the repository root on the cluster:

    sbatch --nodelist=haskell slurm/check_equivalence.sh 500
    sbatch --nodelist=haskell --cpus-per-task=62 --mem=8G slurm/check_equivalence.sh 500 python 64
    sbatch --nodelist=haskell slurm/check_equivalence.sh 500 numpy

## AI use
Written with assistance from Claude (Anthropic); results copied from the Slurm logs.
