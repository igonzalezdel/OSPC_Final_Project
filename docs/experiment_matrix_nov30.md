
# November 30 HPC Experiment Matrix

**Status:** Proposed protocol for team review
**Branch:** Helen
**Purpose:** Finalize the experiment configurations and comparison methodology before using shared HPC resources.

## 1. Objective

The objective is to characterize the railway disruption simulation using three complementary parallel-computing approaches:

1. Python multiprocessing with the existing Python Floyd–Warshall kernel.
2. Python multiprocessing with the NumPy-accelerated kernel.
3. MPI using `mpi4py`.

The experiments distinguish between:

- **Strong scaling:** Keep the total workload fixed while increasing the number of workers or ranks.
- **Weak scaling:** Increase the total workload proportionally with the number of workers, keeping work per worker constant.

The existing Python multiprocessing and MPI strong-scaling results will be reused rather than automatically repeated. New experiments will focus on NumPy strong scaling and Python multiprocessing weak scaling.

This document defines the experimental protocol. It does not claim that the proposed experiments have already been executed.

## 2. Shared experimental conditions

| Parameter | Configuration |
|---|---|
| Dataset | Madrid Cercanías, 60 busiest stations |
| Strong-scaling workload | 100,000 scenarios |
| Random seed | 42 |
| Worker/rank configurations | 1, 2, 4, 8, 16, 32 |
| Repetitions | 5 per configuration |
| Preferred node | `haskell`, subject to availability |
| CPUs per worker/rank | 2 Slurm CPUs |
| Maximum CPU allocation | 64 Slurm CPUs |
| Memory request | 8 GB |
| Time limit | 2 hours |
| Numerical thread limits | OMP, OpenBLAS, MKL and NumExpr = 1 |

All configurations within the same experiment must use the same dataset, seed, scenario-generation semantics, code version and HPC node.

Scenario IDs must start at zero and follow the same deterministic generation procedure. Record the Git commit, node, Slurm job ID, date and node load for every run.

Respect the cluster limits:
- Maximum 64 Slurm CPUs per user.
- Maximum four running jobs and eight submitted jobs.
- A 32-worker job requires 64 Slurm CPUs.
- Stop the JupyterHub session before requesting all 64 CPUs, as the session may reserve two CPUs.
- Submit experiments in batches when necessary.

Use `haskell` if available. If another node must be used, pin all configurations within that experiment to the same node and document the change. Check node availability and reservations before submitting jobs.

## 3. Experiment A — Python multiprocessing strong scaling

**Status: Completed. Reuse existing results.**

| Parameter | Configuration |
|---|---|
| Implementation | Multiprocessing |
| Kernel | Python |
| Total scenarios | 100,000 |
| Workers | 1, 2, 4, 8, 16, 32 |
| Repetitions | 5 per configuration |
| CPU allocation | 2, 4, 8, 16, 32, 64 CPUs |
| Historical node | `haskell` |
| Historical CSV | `docs/timings/strong_scaling_haskell.csv` |

The existing CSV contains 35 runs: five repetitions for each of the six multiprocessing configurations, plus five sequential reference runs.

This experiment is already completed and should not be repeated without a specific technical reason. The sequential implementation is the Python reference baseline, not a NumPy sequential baseline.

Validation:

```bash
python scripts/validate_timings.py docs/timings/strong_scaling_haskell.csv --min-reps 5
```

## 4. Experiment B — NumPy multiprocessing strong scaling

**Status: Planned. New measurement required.**

| Parameter | Configuration |
|---|---|
| Implementation | Multiprocessing |
| Kernel | NumPy |
| Total scenarios | 100,000 |
| Workers | 1, 2, 4, 8, 16, 32 |
| Repetitions | 5 per configuration |
| CPU allocation | 2, 4, 8, 16, 32, 64 CPUs |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/numpy_scaling_haskell.csv` |

The purpose is to measure the scaling behavior of the NumPy kernel without repeating the existing Python sequential baseline.

Submission command:

```bash
bash slurm/submit_numpy_scaling.sh 100000 5 results/timings/numpy_scaling_haskell.csv haskell
```

Before the full sweep, run a small smoke test and verify:
- The NumPy kernel is actually selected.
- The CSV is written using the expected schema.
- The correct node and Git commit are recorded.
- The run completes successfully.

After the full sweep, validate the CSV:

```bash
python scripts/validate_timings.py results/timings/numpy_scaling_haskell.csv --min-reps 5
```

The historical Python results and new NumPy results may differ in code version, execution date and node load. Therefore, their comparison must disclose these differences and should be treated as indicative rather than a perfectly controlled kernel-only comparison.

## 5. Experiment C — Python multiprocessing weak scaling

**Status: Planned. New measurement required.**

Weak scaling keeps the average number of scenarios per worker constant while increasing the worker count.

We define the target workload as an average of 3,125 scenarios per worker, matching the average workload per rank in the 100,000-scenario, 32-worker configuration.

| Workers | Average scenarios per worker | Total scenarios | CPUs |
|---:|---:|---:|---:|
| 1 | 3,125 | 3,125 | 2 |
| 2 | 3,125 | 6,250 | 4 |
| 4 | 3,125 | 12,500 | 8 |
| 8 | 3,125 | 25,000 | 16 |
| 16 | 3,125 | 50,000 | 32 |
| 32 | 3,125 | 100,000 | 64 |
| Parameter | Configuration |
|---|---|
| Implementation | Multiprocessing |
| Kernel | Python |
| Seed | 42 |
| Repetitions | 5 per configuration |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/weak_scaling_haskell.csv` |

Use scenario IDs starting at zero for each workload size. Smaller workloads should therefore be prefixes of larger workloads, preserving reproducibility.

The multiprocessing implementation divides scenario IDs into contiguous chunks (four chunks per worker by default) and dynamically distributes them through the process pool. Therefore, 3,125 is the average workload per worker, not a fixed assignment of exactly 3,125 scenarios to each process. The existing strong-scaling wrapper uses a fixed scenario count and is not suitable for this experiment. Submit each configuration individually through `slurm/benchmark.sh`, changing the worker count, scenario count and CPU allocation according to the table.

Example for one worker:

```bash
sbatch --nodelist=haskell --cpus-per-task=2 slurm/benchmark.sh multiprocessing 1 3125 5 results/timings/weak_scaling_haskell.csv python
```

Repeat for the other five configurations, using the corresponding scenario and CPU values in the table.

Validate the final CSV:

```bash
python scripts/validate_timings.py results/timings/weak_scaling_haskell.csv --min-reps 5
```

Interpretation: ideally, elapsed time should remain approximately stable as workload and resources increase proportionally. Discuss deviations using measured overhead, node load and scheduling costs.

Do not compare weak-scaling runtimes directly with strong-scaling runtimes because their total workloads differ.

## 6. Experiment D — MPI strong scaling

**Status: Historical sweep completed. Reuse existing results.**

| Parameter | Historical configuration |
|---|---|
| Implementation | MPI (`mpi4py`) |
| Kernel | Python |
| Total scenarios | 100,000 |
| Random seed | 42 |
| Ranks | 1, 2, 4, 8, 16, 32 |
| Repetitions | 5 per configuration |
| CPUs per rank | 2 |
| Node | `haskell` |
| Git commit | `5e72ef3` |
| Historical CSV | `docs/timings/mpi_scaling_haskell.csv` |

The historical MPI CSV contains 30 rows, with five repetitions per rank configuration. All rows record the same node, commit, seed, workload and Python kernel.

The original MPI submission wrapper did not enforce node pinning across separate jobs, although the historical CSV records all runs on `haskell`. The updated wrapper now supports an optional node argument:

```bash
bash slurm/submit_mpi_scaling.sh 100000 5 results/timings/mpi_scaling.csv haskell
```

Do not automatically repeat the historical MPI sweep.

The MPI and multiprocessing experiments were performed on different days and under different node loads. Their speed comparison is therefore indicative, not a controlled demonstration that one implementation is intrinsically faster.

Before using the MPI results in the final report, retain the MPI correctness-check output and confirm that the relevant MPI source and validation files are included in the final project branch.

## 7. Correctness and numerical validation

Correctness must be established before interpreting performance.

For sequential versus multiprocessing equivalence:

```bash
sbatch slurm/check_equivalence.sh 500
```

For MPI equivalence:

```bash
sbatch slurm/check_mpi_equivalence.sh 500
```

The existing MPI checker covers ranks 1, 2, 4, 8 and 16. Since the performance sweep includes 32 ranks, verify 32-rank correctness separately before relying on its performance result.

Comparison rules:

| Output | Acceptance criterion |
|---|---|
| Scenario IDs and ordering | Exact |
| `n_disruptions` | Exact |
| `n_blocked` | Exact |
| `disconnected_pairs` | Exact |
| `lost_trips` | Exact |
| `extra_delay_min` | Relative tolerance 1e-9; absolute tolerance 1e-6 passenger-minutes |

The floating-point tolerance accommodates possible differences in summation order, particularly with NumPy. Do not silently relax tolerances if a test fails.

For every timing CSV:
- Require five unique repetitions per configuration.
- Require a consistent seed and workload within each configuration.
- Check for empty or invalid timing fields.
- Confirm elapsed time is not smaller than the measured components.
- Verify that all rows in a scaling experiment use the intended node and code version.
- Inspect node load and flag unusually noisy runs.

The existing `scripts/validate_timings.py` checks schema, numeric fields, repetition uniqueness, minimum repetitions and seed consistency. It does not independently enforce node consistency, so inspect the `node` column separately.

## 8. Timing and comparison protocol

Use the median of five repetitions as the main reported runtime. Also report minimum, maximum and spread.

```text
spread (%) = (maximum elapsed time - minimum elapsed time) / median elapsed time × 100
```

For strong scaling:

```text
speedup(p) = median runtime at 1 worker / median runtime at p workers

efficiency(p) = speedup(p) / p
```

Use the one-worker multiprocessing result as the multiprocessing strong-scaling baseline. Report the sequential Python reference separately.

For MPI, use the one-rank MPI result as the MPI strong-scaling baseline. Do not use the sequential or multiprocessing baseline to calculate MPI parallel efficiency.

For weak scaling, report elapsed time against worker count and total scenarios. Discuss whether runtime remains approximately stable as workload and resources increase proportionally.

Do not mix different nodes or code versions without explicitly identifying the limitation. Include node load and Git commit in result tables or accompanying metadata.

## 9. Smoke tests and execution order

Before each full new sweep:

1. Confirm the working tree is clean and record the Git commit.
2. Confirm the selected node is available.
3. Run a small smoke test, for example 2,000 scenarios and one or two repetitions.
4. Confirm the output CSV schema, kernel, node, commit and job metadata.
5. Run correctness and timing validation.
6. Submit the full experiment only after the smoke test succeeds.

Recommended order:

1. NumPy multiprocessing smoke test.
2. NumPy multiprocessing strong-scaling sweep.
3. Weak-scaling smoke test.
4. Weak-scaling sweep.
5. MPI correctness verification and review of historical evidence.

Submit jobs in batches, respecting cluster CPU and queue limits. Avoid running multiple 32-worker jobs simultaneously.

## 10. Results storage and reproducibility

Keep intermediate outputs and Slurm logs in ignored directories:

```text
results/
logs/
```

After validation, store final timing CSVs in:

```text
docs/timings/
```

Store essential correctness evidence and validation summaries in:

```text
docs/validation/
```

Keep plotting scripts and reproducible analysis in the repository. Generate final figures from committed CSVs rather than manually edited values.

Every final result must be traceable to:
- Dataset and scenario count.
- Seed and scenario-ID convention.
- Implementation, kernel and worker/rank count.
- Repetition number.
- Git commit.
- Node and Slurm job ID.
- Timing fields and node load.

## 11. Proposed ownership and team decisions

The following is the proposed allocation of responsibilities. The team should assign a person to each role during review; authorship of an existing file does not automatically imply responsibility for running or validating an experiment.

| Work item | Proposed responsible role | Required output |
|---|---|---|
| NumPy benchmark smoke test and strong-scaling sweep | NumPy benchmark operator | Smoke-test evidence, completed timing CSV and validation summary |
| Weak-scaling runs | Weak-scaling operator | Completed timing CSV, configuration record and validation summary |
| MPI correctness evidence and historical results | MPI validation operator | Correctness-test output and verified historical MPI results |
| Timing validation and plots | Results analyst | Validated CSVs, summary statistics and scaling plots |
| Final comparison and report integration | Report integrator | Comparison of Python, NumPy and MPI results, with limitations clearly stated |

### Proposed configuration decisions

| Decision | Proposal | Reason |
|---|---|---|
| HPC node | Use `haskell` for the planned runs | Keeps the planned experiments on the same designated node |
| Repetitions | Five repetitions per configuration | Provides a consistent basis for median and variability summaries |
| NumPy strong scaling | 100,000 scenarios; workers 1, 2, 4, 8, 16 and 32 | Matches the existing Python strong-scaling workload |
| Weak scaling | 3,125 scenarios per worker on average; workers 1, 2, 4, 8, 16 and 32 | Keeps workload per worker constant while total workload increases |
| MPI results | Reuse the existing five-repetition historical sweep | Avoids duplicating a completed experiment |
| MPI-versus-multiprocessing comparison | Use historical results as indicative only; do not claim a controlled head-to-head comparison | The historical runs were collected on different days and under potentially different cluster loads |
| Execution order | Check cluster availability; run smoke tests; run NumPy strong scaling; run weak scaling; validate and archive results | Detects configuration problems before longer jobs and makes validation part of the workflow |
| Result storage | Keep raw run outputs and logs under `results/` and `logs/`; archive validated CSVs under `docs/timings/` | Separates temporary execution output from reproducible project evidence |

### Decisions for team review

The team is asked to confirm or amend the proposed configurations, assign a person to each responsibility above, confirm availability of `haskell` and the required Slurm resources, and approve the execution order.

Any change to workload size, worker counts, repetitions, node, or software configuration must be recorded in the matrix before the corresponding benchmark is run. A new controlled MPI-versus-multiprocessing comparison is recommended only if the team has sufficient time and cluster capacity; it is not required to reproduce the historical MPI results.

## 12. Limitations

- Historical Python multiprocessing and MPI measurements were taken on different days.
- Historical MPI rows share the same node, commit, seed, kernel and repetition count, but the original wrapper did not enforce node pinning.
- The NumPy and weak-scaling experiments are planned, not completed.
- The weak-scaling workload of 3,125 average scenarios per worker is an experimental choice based on the 32-worker strong-scaling workload.
- Shared-node load can affect timing. Record it and interpret outliers cautiously.
- This matrix does not authorize or submit HPC jobs. Team review and confirmation of cluster availability are required first.

## 13. AI Use and Acknowledgement

ChatGPT (OpenAI) was used as an AI assistance tool to support the organization of the experiment matrix, clarify benchmarking procedures, and improve the documentation of the HPC experiment protocol.

The proposed configurations, commands, comparisons and explanations were reviewed and adapted by the student to reflect the project's implementation, available benchmark results and course requirements. The final document and its technical content remain subject to verification and validation by the project team.
