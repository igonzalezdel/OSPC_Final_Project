
# Final HPC Experiment Matrix

**Status:** Revised protocol for team review
**Purpose:** Finalize the experiment configurations and comparison methodology before using shared HPC resources, incorporating Professor Turilli's progress-review feedback.

## 1. Objective

The objective is to characterize the railway disruption simulation using three complementary parallel-computing approaches:

1. Python multiprocessing with the existing Python Floyd–Warshall kernel.
2. Python multiprocessing with the NumPy-accelerated kernel.
3. MPI using `mpi4py`.

The professor confirmed that multiprocessing across scenarios and NumPy vectorization within or across scenarios satisfy the requirement for two approaches operating at different levels, with MPI as the additional technique.

The experiments distinguish between:

- **Strong scaling:** Keep the total workload fixed while increasing the number of workers or ranks.
- **Weak scaling:** Increase the total workload proportionally with the number of workers, keeping work per worker constant.

The existing Python multiprocessing and MPI strong-scaling results will be preserved as preliminary results. Following the professor's feedback, final experiments will use a larger validated workload, include a 64-worker hyperthreading configuration, and compare multiprocessing and MPI within the same Slurm job.

Additional experiments will focus on NumPy strong scaling, Python multiprocessing weak scaling, and the investigation of chunk size and worker utilization.

This document defines the experimental protocol. It does not claim that the proposed experiments have already been executed.

## 2. Shared experimental conditions

| Parameter | Configuration |
|---|---|
| Dataset | Madrid Cercanías, 60 busiest stations |
| Preliminary strong-scaling workload | 100,000 scenarios |
| Proposed final strong-scaling workload | 110,000 scenarios, subject to sequential baseline validation |
| Random seed | 42 |
| Worker/rank configurations | 1, 2, 4, 8, 16, 32 |
| Additional worker configuration | 64 workers on 64 logical CPUs |
| Repetitions | At least 5 per configuration |
| Preferred node | `haskell`, subject to availability |
| CPUs per worker/rank | 2 Slurm CPUs up to 32 workers/ranks; 1 per worker at 64 workers |
| Maximum CPU allocation | 64 Slurm CPUs |
| Memory request | 8 GB, subject to validation |
| Time limit | 2 hours, subject to experiment duration |
| Numerical thread limits | OMP, OpenBLAS, MKL and NumExpr = 1 |

### Final workload selection

The preliminary sequential median was approximately 582.16 seconds for 100,000 scenarios, equivalent to approximately 5.82 ms per scenario.

Assuming approximately linear growth in runtime:

```text
Estimated runtime = 582.16 × (110,000 / 100,000)
                  = 640.38 seconds
```

Following the professor's recommendation, start with approximately 110,000 scenarios and collect at least five pure sequential measurements. The median elapsed time must be strictly greater than 600 seconds.

If the median does not exceed 600 seconds, increase the workload and repeat the sequential measurements before conducting the final strong-scaling experiments.

Once validated, use the same final scenario count (`N_FINAL`) across the comparable strong-scaling configurations.

All configurations within the same experiment must use the same dataset, seed, scenario-generation semantics, code version and HPC node.

Scenario IDs must start at zero and follow the same deterministic generation procedure. Record the Git commit, node, Slurm job ID, date and node load for every run.

Respect the cluster limits:
- Maximum 64 Slurm CPUs per user.
- Maximum four running jobs and eight submitted jobs.
- A 32-worker job requires 64 Slurm CPUs.
- The additional 64-worker configuration uses 64 logical CPUs through hyperthreading, rather than requesting 128 CPUs.
- Stop the JupyterHub session before requesting all 64 CPUs, as the session may reserve two CPUs.
- Submit experiments in batches when necessary.

Use `haskell` if available. If another node must be used, pin all configurations within that experiment to the same node and document the change. Check node availability and reservations before submitting jobs.

Verify actual CPU allocation and affinity. Allocating two logical CPUs per worker does not automatically guarantee that each worker is pinned to a separate physical core.

## 3. Experiment A — Python multiprocessing strong scaling

**Status: Preliminary sweep completed. Final measurement required.**

### Preliminary results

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

The professor accepted this experiment as the first strong-scaling result. Preserve the existing measurements, but conduct a separate final sweep with the validated larger workload. The sequential implementation is the Python reference baseline, not a NumPy sequential baseline.

Validation:

```bash
python scripts/validate_timings.py docs/timings/strong_scaling_haskell.csv --min-reps 5
```

### Final strong-scaling configuration

| Parameter | Configuration |
|---|---|
| Implementation | Pure sequential and multiprocessing |
| Kernel | Python |
| Total scenarios | Validated final workload (`N_FINAL`) |
| Workers | 1, 2, 4, 8, 16, 32, 64 |
| Repetitions | At least 5 per configuration |
| CPU allocation | 2, 4, 8, 16, 32, 64, 64 CPUs |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/final_python_scaling.csv` |

Retain the one-worker multiprocessing configuration to measure the overhead relative to the pure sequential implementation.

The 64-worker configuration deliberately uses hyperthreads. Compare its performance with the 32-worker configuration, distinguishing logical CPUs from physical cores.

The current `slurm/benchmark.sh` requires two logical CPUs per worker, and `scripts/run_benchmark.py` rejects configurations with more workers than physical cores. Both must be adapted before the 64-worker experiment can run.

Allow intentional hyperthreading without permitting oversubscription beyond the allocated logical CPUs.

Coordinate the final multiprocessing measurements with Experiment D so that the same runs can be used for the controlled MPI comparison.

## 4. Experiment B — NumPy multiprocessing strong scaling

**Status: Planned. Dedicated equivalence check and new measurement required.**

| Parameter | Configuration |
|---|---|
| Implementation | Multiprocessing |
| Kernel | NumPy |
| Total scenarios | Validated final workload (`N_FINAL`) |
| Workers | 1, 2, 4, 8, 16, 32 |
| Repetitions | At least 5 per configuration |
| CPU allocation | 2, 4, 8, 16, 32, 64 CPUs |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/final_numpy_scaling.csv` |

The purpose is to measure the scaling behavior of the NumPy kernel using the same validated workload as the final Python sequential baseline.

The one-worker NumPy configuration helps distinguish the benefit of vectorization from the additional benefit of distributing scenarios across multiple workers. This configuration still uses the multiprocessing driver and therefore includes its associated overhead.

Submission command:

```bash
bash slurm/submit_numpy_scaling.sh "$N_FINAL" 5 results/timings/final_numpy_scaling.csv haskell
```

Before the full sweep, run a small smoke test and verify:
- The NumPy kernel is actually selected.
- The CSV is written using the expected schema.
- The correct node and Git commit are recorded.
- The run completes successfully.

Additionally, following the professor's feedback, perform a dedicated NumPy equivalence check against the sequential Python implementation:

```bash
python scripts/check_equivalence.py --scenarios 500 --workers 1 2 4 8 16 32 --kernel numpy
```

Execute this command within an appropriate Slurm allocation and preserve the validation output. The current `slurm/check_equivalence.sh` wrapper does not forward the kernel argument and therefore requires adaptation or a dedicated batch invocation.

After the full sweep, validate the CSV:

```bash
python scripts/validate_timings.py results/timings/final_numpy_scaling.csv --min-reps 5
```

Compare the NumPy and Python results using the same workload, kernel-specific configuration, node and comparable timing conditions. Disclose differences in execution date, code version or node load where applicable.

Report overall speedup against the pure sequential Python reference. Distinguish the benefit of NumPy vectorization from the scalability of the multiprocessing pool itself.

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

The 64-worker configuration may be included as an additional weak-scaling experiment with 200,000 scenarios and 64 logical CPUs, subject to resource and memory validation. This is separate from the required 64-worker strong-scaling experiment.

| Parameter | Configuration |
|---|---|
| Implementation | Multiprocessing |
| Kernel | Python |
| Seed | 42 |
| Repetitions | At least 5 per configuration |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/weak_scaling_haskell.csv` |

Use scenario IDs starting at zero for each workload size. Smaller workloads should therefore be prefixes of larger workloads, preserving reproducibility.

The multiprocessing implementation divides scenario IDs into contiguous chunks (four chunks per worker by default) and dynamically distributes them through the process pool. Therefore, 3,125 is the average workload per worker, not a fixed assignment of exactly 3,125 scenarios to each process. The existing strong-scaling wrapper uses a fixed scenario count and is not suitable for this experiment. Submit each configuration individually through `slurm/benchmark.sh`, changing the worker count, scenario count and CPU allocation according to the table.

Use a consistent chunk-size policy across the weak-scaling configurations and document the selected value.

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

**Status: Historical sweep completed. Final controlled comparison required.**

### Preliminary results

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

This command illustrates the existing independent MPI submission procedure, not the required final same-job comparison.

Preserve the historical MPI sweep as preliminary evidence.

The MPI and multiprocessing experiments were performed on different days and under different node loads. Their speed comparison is therefore indicative, not a controlled demonstration that one implementation is intrinsically faster.

The MPI implementation and preliminary results are now integrated into `main`.

### Final MPI and multiprocessing comparison

Following the professor's feedback, run multiprocessing and MPI within the same Slurm job for each paired configuration.

| Parameter | Final configuration |
|---|---|
| Implementations | Multiprocessing and MPI |
| Kernel | Python |
| Total scenarios | Validated final workload (`N_FINAL`) |
| Random seed | 42 |
| Workers/ranks | 1, 2, 4, 8, 16, 32 |
| Repetitions | At least 5 per configuration |
| Node | Same node and Slurm allocation |
| Output CSV | `results/timings/final_mpi_scaling.csv` |

Include a 64-rank MPI configuration if feasible and useful for comparison with the required 64-worker multiprocessing configuration.

Use equivalent CPU allocations and comparable timing boundaries. Record the actual CPU affinity of workers and ranks.

Where feasible, alternate multiprocessing and MPI execution:

| Repetition | First implementation | Second implementation |
|---:|---|---|
| 1 | Multiprocessing | MPI |
| 2 | MPI | Multiprocessing |
| 3 | Multiprocessing | MPI |
| 4 | MPI | Multiprocessing |
| 5 | Multiprocessing | MPI |

If necessary, divide experiments into smaller paired batches to respect the Slurm time limit, preserving unique repetition numbers and matched allocations.

The existing independent submission wrappers do not implement this controlled comparison. Prepare and validate a dedicated same-job benchmark procedure before execution.

Record MPI communication overhead, broadcast and gather times, and minimum, mean and maximum rank computation times.

Compare these measurements with multiprocessing worker utilization to investigate the difference between static MPI block assignment and dynamic multiprocessing chunk distribution.

Before using the final MPI results in the report, retain the MPI correctness-check output and confirm equivalence for the rank configurations included in the final comparison.

## 7. Correctness and numerical validation

Correctness must be established before interpreting performance.

The professor independently reproduced the quick start from a fresh clone, obtained identical sequential and parallel results with both kernels, and reported that all 40 tests passed.

Retain this confirmation as preliminary validation and collect dedicated equivalence evidence for the final experimental configurations.

For sequential versus multiprocessing equivalence:

```bash
sbatch slurm/check_equivalence.sh 500
```

For MPI equivalence:

```bash
sbatch slurm/check_mpi_equivalence.sh 500
```

For NumPy equivalence:

```bash
python scripts/check_equivalence.py --scenarios 500 --workers 1 2 4 8 16 32 --kernel numpy
```

The NumPy command must be executed within an appropriate Slurm allocation.

The existing MPI checker covers ranks 1, 2, 4, 8 and 16. Since the performance sweep includes 32 ranks, verify 32-rank correctness separately before relying on its performance result. Extend the correctness checks to the additional 64-worker or rank configurations used in the final experiments.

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
- Require five unique repetitions per configuration, or more.
- Require a consistent seed and workload within each configuration.
- Check for empty or invalid timing fields.
- Confirm elapsed time is not smaller than the measured components.
- Verify that all rows in a scaling experiment use the intended node and code version.
- Verify the logical CPU allocation and physical-core configuration.
- Inspect node load and flag unusually noisy runs.

The existing `scripts/validate_timings.py` checks schema, numeric fields, repetition uniqueness, minimum repetitions and seed consistency. It does not independently enforce node consistency, so inspect the `node` column separately. Treat insufficient-repetition and mixed-commit warnings as issues requiring review before accepting final results.

## 8. Timing and comparison protocol

Use the median of at least five repetitions as the main reported runtime. Also report minimum, maximum and spread.

```text
spread (%) = (maximum elapsed time - minimum elapsed time) / median elapsed time × 100
```

For strong scaling:

```text
speedup(p) = median pure sequential runtime / median runtime at p workers or ranks

efficiency(p) = speedup(p) / p
```

Following the professor's feedback, use the pure sequential Python implementation as the common speedup reference for multiprocessing, NumPy and MPI.

For the preliminary 100,000-scenario results, the sequential reference is approximately 582.16 seconds. For the final experiments, use the new measured sequential median for the validated final workload.

Report the overhead of the one-worker multiprocessing implementation separately:

```text
pool overhead (s) = median pool(1) runtime - median sequential runtime

pool overhead (%) = pool overhead (s) / median sequential runtime × 100
```

This measures the net overhead of the one-worker multiprocessing execution path, rather than process startup alone. Use the separately recorded pool startup time to investigate that component.

For NumPy, distinguish overall speedup relative to sequential Python from scaling within the NumPy process pool.

For weak scaling, report elapsed time against worker count and total scenarios. Discuss whether runtime remains approximately stable as workload and resources increase proportionally.

Weak-scaling efficiency may additionally be reported as:

```text
weak-scaling efficiency(p) = T_weak(1) / T_weak(p)
```

Interleave repetitions where feasible. If repetitions are executed back to back within one allocation, disclose this in the report, since their spread may not represent variability across independent allocations.

Ensure comparable timing boundaries between implementations. The current MPI elapsed time excludes launcher startup, while multiprocessing timing includes internal pool startup. Record these differences and, where feasible, measure complete execution wall time separately.

Do not mix different nodes or code versions without explicitly identifying the limitation. Include node load and Git commit in result tables or accompanying metadata.

## 9. Smoke tests and execution order

### Experiment E — Chunk size and worker utilization

**Status: Planned following the professor's feedback.**

The preliminary multiprocessing results show a drop in efficiency from eight workers onward. The professor identified potential load imbalance during the final round of chunks and the absence of worker CPU pinning as explanations to investigate.

The current multiprocessing implementation uses four chunks per worker by default.

Test the following configurations:

| Workers | Chunks per worker |
|---:|---|
| 8 | 1, 4, 16, 64 |
| 16 | 1, 4, 16, 64 |
| 32 | 1, 4, 16, 64 |

These worker counts are proposed because the efficiency drop becomes visible from eight workers onward.

Keep the workload, seed, kernel, node and CPU allocation consistent when comparing chunk configurations at the same worker count.

Record:
- Total elapsed time.
- Number of chunks and scenarios processed by each worker.
- Time each worker spends actively computing chunks.
- Worker identifiers and CPU affinity where available.
- Chunk completion times where practical.

Use these measurements to investigate differences in worker utilization, idle time, scheduling overhead and tail load imbalance.

Smaller chunks may improve load balancing but increase scheduling overhead. Larger chunks may reduce scheduling overhead but leave fewer opportunities to redistribute work.

Where feasible, compare pinned and unpinned workers while keeping other conditions constant. Compare the findings with MPI's static block assignment and pinned ranks.

The multiprocessing driver already supports `--chunks-per-worker`, but the current benchmark runner does not forward this option. Extend the benchmark pipeline and add worker busy-time logging before running the experiment.

Record the chunk configuration in the timing metadata or use separate CSV files for different chunk configurations. The current timing validator does not distinguish chunk-size configurations.

Check whether the instrumentation itself introduces measurable overhead.

Treat load imbalance and CPU affinity as hypotheses until supported by the experimental results.

### Smoke tests

Before each full new sweep:

1. Confirm the working tree is clean and record the Git commit.
2. Confirm the selected node is available.
3. Run a small smoke test, for example 2,000 scenarios and one or two repetitions.
4. Confirm the output CSV schema, kernel, node, commit and job metadata.
5. Run correctness and timing validation.
6. Submit the full experiment only after the smoke test succeeds.

Recommended order:

1. Confirm the revised experiment matrix and responsibilities.
2. Validate the final sequential workload.
3. Prepare and validate the hyperthreading, chunk-size and same-job benchmarking adjustments.
4. Complete the required equivalence checks.
5. Conduct the chunk-size and worker-utilization investigation.
6. Conduct the coordinated final Python multiprocessing and MPI strong-scaling measurements.
7. NumPy multiprocessing smoke test and strong-scaling sweep.
8. Weak-scaling smoke test and sweep.
9. Validate, archive and analyze the final measurements.

Independent experiments may proceed in parallel where their prerequisites and available cluster resources permit.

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

Preserve the accepted preliminary timing CSVs and use distinct filenames for final experiments.

Proposed additional output files include:

| Experiment | Output file |
|---|---|
| Final sequential and Python multiprocessing | `final_python_scaling.csv` |
| Final NumPy | `final_numpy_scaling.csv` |
| Final MPI | `final_mpi_scaling.csv` |
| Weak scaling | `weak_scaling_haskell.csv` |
| Chunk-size investigation | `final_chunk_scaling.csv` |
| Worker utilization | `final_worker_utilization.csv` |

The chunk-size output must distinguish chunk configurations and affinity settings.

Every final result must be traceable to:
- Dataset and scenario count.
- Seed and scenario-ID convention.
- Implementation, kernel and worker/rank count.
- Repetition number.
- Git commit.
- Node and Slurm job ID.
- Logical CPU allocation and physical-core configuration.
- Chunk configuration, where applicable.
- Timing fields and node load.

## 11. Proposed ownership and team decisions

The following is the proposed allocation of responsibilities. The team should assign a person to each role during review; authorship of an existing file does not automatically imply responsibility for running or validating an experiment.

| Work item | Proposed responsible role | Required output |
|---|---|---|
| Final sequential and multiprocessing sweep | Python benchmark operator | Validated sequential workload, completed timing CSV and validation summary |
| NumPy benchmark smoke test and strong-scaling sweep | NumPy benchmark operator | Dedicated equivalence evidence, smoke-test evidence, completed timing CSV and validation summary |
| Weak-scaling runs | Weak-scaling operator | Completed timing CSV, configuration record and validation summary |
| Final MPI correctness and same-job comparison | MPI benchmark operator | Correctness-test output, controlled comparison and verified MPI results |
| Chunk-size and worker-utilization investigation | Load-balancing experiment operator | Chunk-size timings, worker utilization logs and interpretation |
| Timing validation and plots | Results analyst | Validated CSVs, summary statistics and scaling plots |
| Final comparison and report integration | Report integrator | Comparison of Python, NumPy and MPI results, with limitations clearly stated |

### Proposed configuration decisions

| Decision | Proposal | Reason |
|---|---|---|
| HPC node | Use `haskell` for the planned runs | Keeps the planned experiments on the same designated node |
| Repetitions | At least five repetitions per configuration | Provides a consistent basis for median and variability summaries |
| Final strong-scaling workload | Approximately 110,000 scenarios, subject to sequential validation | Satisfies the required sequential median above 600 seconds |
| NumPy strong scaling | Validated final workload; workers 1, 2, 4, 8, 16 and 32 | Matches the final Python strong-scaling workload |
| Weak scaling | 3,125 scenarios per worker on average; workers 1, 2, 4, 8, 16 and 32 | Keeps workload per worker constant while total workload increases |
| Hyperthreading | 64 workers on 64 logical CPUs | Investigates performance beyond one worker per physical core |
| MPI results | Preserve the historical sweep and perform final controlled measurements | Retains preliminary evidence while satisfying the professor's feedback |
| MPI-versus-multiprocessing comparison | Execute paired runs within the same Slurm job | Reduces differences in experimental conditions |
| Speedup baseline | Pure sequential Python median | Uses a consistent reference across implementations |
| Chunk-size investigation | Test 1, 4, 16 and 64 chunks per worker | Investigates load imbalance and scheduling overhead |
| Execution order | Validate baseline, prepare changes, run smoke tests and equivalence checks, execute experiments, validate and archive results | Detects configuration problems before longer jobs and makes validation part of the workflow |
| Result storage | Keep raw run outputs and logs under `results/` and `logs/`; archive validated CSVs under `docs/timings/` | Separates temporary execution output from reproducible project evidence |

### Decisions for team review

The team is asked to confirm or amend the proposed configurations, assign a person to each responsibility above, confirm availability of `haskell` and the required Slurm resources, and approve the execution order.

Any change to workload size, worker counts, repetitions, node, or software configuration must be recorded in the matrix before the corresponding benchmark is run.

Coordinate the final Python and MPI experiments to avoid duplicate benchmark execution. Individual task owners and reviewers are maintained in the project task board.

The additional experiments requested by the professor must be completed before December 15. The November 30 presentation submission deadline remains unchanged unless the professor confirms otherwise.

Use verified available results in the presentation and clearly distinguish preliminary findings from pending measurements. Include the railway network visualization and representative disruption to support the business explanation.

## 12. Limitations

- Historical Python multiprocessing and MPI measurements were taken on different days.
- Historical MPI rows share the same node, commit, seed, kernel and repetition count, but the original wrapper did not enforce node pinning.
- The proposed final workload must be validated through pure sequential measurements.
- The final strong-scaling, NumPy, weak-scaling and chunk-size experiments remain planned until their results are recorded and validated.
- The weak-scaling workload of 3,125 average scenarios per worker is an experimental choice based on the 32-worker strong-scaling workload.
- Shared-node load can affect timing. Record it and interpret outliers cautiously.
- Back-to-back repetitions within one allocation may underestimate variability across independent allocations.
- Hyperthreads share physical-core resources and should not be interpreted as additional physical cores.
- CPU allocation does not automatically guarantee individual worker pinning.
- Timing boundaries and instrumentation overhead must be considered when comparing implementations.
- The proposed explanation for the multiprocessing efficiency drop must be tested rather than presented as a confirmed cause.
- This matrix does not authorize or submit HPC jobs. Team review and confirmation of cluster availability are required first.

## 13. AI Use and Acknowledgement


# Final HPC Experiment Matrix

**Status:** Revised protocol for team review
**Purpose:** Finalize the experiment configurations and comparison methodology before using shared HPC resources, incorporating Professor Turilli's progress-review feedback.

## 1. Objective

The objective is to characterize the railway disruption simulation using three complementary parallel-computing approaches:

1. Python multiprocessing with the existing Python Floyd–Warshall kernel.
2. Python multiprocessing with the NumPy-accelerated kernel.
3. MPI using `mpi4py`.

The professor confirmed that multiprocessing across scenarios and NumPy vectorization within or across scenarios satisfy the requirement for two approaches operating at different levels, with MPI as the additional technique.

The experiments distinguish between:

- **Strong scaling:** Keep the total workload fixed while increasing the number of workers or ranks.
- **Weak scaling:** Increase the total workload proportionally with the number of workers, keeping work per worker constant.

The existing Python multiprocessing and MPI strong-scaling results will be preserved as preliminary results. Following the professor's feedback, final experiments will use a larger validated workload, include a 64-worker hyperthreading configuration, and compare multiprocessing and MPI within the same Slurm job.

Additional experiments will focus on NumPy strong scaling, Python multiprocessing weak scaling, and the investigation of chunk size and worker utilization.

This document defines the experimental protocol. It does not claim that the proposed experiments have already been executed.

## 2. Shared experimental conditions

| Parameter | Configuration |
|---|---|
| Dataset | Madrid Cercanías, 60 busiest stations |
| Preliminary strong-scaling workload | 100,000 scenarios |
| Proposed final strong-scaling workload | 110,000 scenarios, subject to sequential baseline validation |
| Random seed | 42 |
| Worker/rank configurations | 1, 2, 4, 8, 16, 32 |
| Additional worker configuration | 64 workers on 64 logical CPUs |
| Repetitions | At least 5 per configuration |
| Preferred node | `haskell`, subject to availability |
| CPUs per worker/rank | 2 Slurm CPUs up to 32 workers/ranks; 1 per worker at 64 workers |
| Maximum CPU allocation | 64 Slurm CPUs |
| Memory request | 8 GB, subject to validation |
| Time limit | 2 hours, subject to experiment duration |
| Numerical thread limits | OMP, OpenBLAS, MKL and NumExpr = 1 |

### Final workload selection

The preliminary sequential median was approximately 582.16 seconds for 100,000 scenarios, equivalent to approximately 5.82 ms per scenario.

Assuming approximately linear growth in runtime:

```text
Estimated runtime = 582.16 × (110,000 / 100,000)
                  = 640.38 seconds
```

Following the professor's recommendation, start with approximately 110,000 scenarios and collect at least five pure sequential measurements. The median elapsed time must be strictly greater than 600 seconds.

If the median does not exceed 600 seconds, increase the workload and repeat the sequential measurements before conducting the final strong-scaling experiments.

Once validated, use the same final scenario count (`N_FINAL`) across the comparable strong-scaling configurations.

All configurations within the same experiment must use the same dataset, seed, scenario-generation semantics, code version and HPC node.

Scenario IDs must start at zero and follow the same deterministic generation procedure. Record the Git commit, node, Slurm job ID, date and node load for every run.

Respect the cluster limits:
- Maximum 64 Slurm CPUs per user.
- Maximum four running jobs and eight submitted jobs.
- A 32-worker job requires 64 Slurm CPUs.
- The additional 64-worker configuration uses 64 logical CPUs through hyperthreading, rather than requesting 128 CPUs.
- Stop the JupyterHub session before requesting all 64 CPUs, as the session may reserve two CPUs.
- Submit experiments in batches when necessary.

Use `haskell` if available. If another node must be used, pin all configurations within that experiment to the same node and document the change. Check node availability and reservations before submitting jobs.

Verify actual CPU allocation and affinity. Allocating two logical CPUs per worker does not automatically guarantee that each worker is pinned to a separate physical core.

## 3. Experiment A — Python multiprocessing strong scaling

**Status: Preliminary sweep completed. Final measurement required.**

### Preliminary results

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

The professor accepted this experiment as the first strong-scaling result. Preserve the existing measurements, but conduct a separate final sweep with the validated larger workload. The sequential implementation is the Python reference baseline, not a NumPy sequential baseline.

Validation:

```bash
python scripts/validate_timings.py docs/timings/strong_scaling_haskell.csv --min-reps 5
```

### Final strong-scaling configuration

| Parameter | Configuration |
|---|---|
| Implementation | Pure sequential and multiprocessing |
| Kernel | Python |
| Total scenarios | Validated final workload (`N_FINAL`) |
| Workers | 1, 2, 4, 8, 16, 32, 64 |
| Repetitions | At least 5 per configuration |
| CPU allocation | 2, 4, 8, 16, 32, 64, 64 CPUs |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/final_python_scaling.csv` |

Retain the one-worker multiprocessing configuration to measure the overhead relative to the pure sequential implementation.

The 64-worker configuration deliberately uses hyperthreads. Compare its performance with the 32-worker configuration, distinguishing logical CPUs from physical cores.

The current `slurm/benchmark.sh` requires two logical CPUs per worker, and `scripts/run_benchmark.py` rejects configurations with more workers than physical cores. Both must be adapted before the 64-worker experiment can run.

Allow intentional hyperthreading without permitting oversubscription beyond the allocated logical CPUs.

Coordinate the final multiprocessing measurements with Experiment D so that the same runs can be used for the controlled MPI comparison.

## 4. Experiment B — NumPy multiprocessing strong scaling

**Status: Planned. Dedicated equivalence check and new measurement required.**

| Parameter | Configuration |
|---|---|
| Implementation | Multiprocessing |
| Kernel | NumPy |
| Total scenarios | Validated final workload (`N_FINAL`) |
| Workers | 1, 2, 4, 8, 16, 32 |
| Repetitions | At least 5 per configuration |
| CPU allocation | 2, 4, 8, 16, 32, 64 CPUs |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/final_numpy_scaling.csv` |

The purpose is to measure the scaling behavior of the NumPy kernel using the same validated workload as the final Python sequential baseline.

The one-worker NumPy configuration helps distinguish the benefit of vectorization from the additional benefit of distributing scenarios across multiple workers. This configuration still uses the multiprocessing driver and therefore includes its associated overhead.

Submission command:

```bash
bash slurm/submit_numpy_scaling.sh "$N_FINAL" 5 results/timings/final_numpy_scaling.csv haskell
```

Before the full sweep, run a small smoke test and verify:
- The NumPy kernel is actually selected.
- The CSV is written using the expected schema.
- The correct node and Git commit are recorded.
- The run completes successfully.

Additionally, following the professor's feedback, perform a dedicated NumPy equivalence check against the sequential Python implementation:

```bash
python scripts/check_equivalence.py --scenarios 500 --workers 1 2 4 8 16 32 --kernel numpy
```

Execute this command within an appropriate Slurm allocation and preserve the validation output. The current `slurm/check_equivalence.sh` wrapper does not forward the kernel argument and therefore requires adaptation or a dedicated batch invocation.

After the full sweep, validate the CSV:

```bash
python scripts/validate_timings.py results/timings/final_numpy_scaling.csv --min-reps 5
```

Compare the NumPy and Python results using the same workload, kernel-specific configuration, node and comparable timing conditions. Disclose differences in execution date, code version or node load where applicable.

Report overall speedup against the pure sequential Python reference. Distinguish the benefit of NumPy vectorization from the scalability of the multiprocessing pool itself.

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

The 64-worker configuration may be included as an additional weak-scaling experiment with 200,000 scenarios and 64 logical CPUs, subject to resource and memory validation. This is separate from the required 64-worker strong-scaling experiment.

| Parameter | Configuration |
|---|---|
| Implementation | Multiprocessing |
| Kernel | Python |
| Seed | 42 |
| Repetitions | At least 5 per configuration |
| Node | `haskell`, subject to availability |
| Output CSV | `results/timings/weak_scaling_haskell.csv` |

Use scenario IDs starting at zero for each workload size. Smaller workloads should therefore be prefixes of larger workloads, preserving reproducibility.

The multiprocessing implementation divides scenario IDs into contiguous chunks (four chunks per worker by default) and dynamically distributes them through the process pool. Therefore, 3,125 is the average workload per worker, not a fixed assignment of exactly 3,125 scenarios to each process. The existing strong-scaling wrapper uses a fixed scenario count and is not suitable for this experiment. Submit each configuration individually through `slurm/benchmark.sh`, changing the worker count, scenario count and CPU allocation according to the table.

Use a consistent chunk-size policy across the weak-scaling configurations and document the selected value.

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

**Status: Historical sweep completed. Final controlled comparison required.**

### Preliminary results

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

This command illustrates the existing independent MPI submission procedure, not the required final same-job comparison.

Preserve the historical MPI sweep as preliminary evidence.

The MPI and multiprocessing experiments were performed on different days and under different node loads. Their speed comparison is therefore indicative, not a controlled demonstration that one implementation is intrinsically faster.

The MPI implementation and preliminary results are now integrated into `main`.

### Final MPI and multiprocessing comparison

Following the professor's feedback, run multiprocessing and MPI within the same Slurm job for each paired configuration.

| Parameter | Final configuration |
|---|---|
| Implementations | Multiprocessing and MPI |
| Kernel | Python |
| Total scenarios | Validated final workload (`N_FINAL`) |
| Random seed | 42 |
| Workers/ranks | 1, 2, 4, 8, 16, 32 |
| Repetitions | At least 5 per configuration |
| Node | Same node and Slurm allocation |
| Output CSV | `results/timings/final_mpi_scaling.csv` |

Include a 64-rank MPI configuration if feasible and useful for comparison with the required 64-worker multiprocessing configuration.

Use equivalent CPU allocations and comparable timing boundaries. Record the actual CPU affinity of workers and ranks.

Where feasible, alternate multiprocessing and MPI execution:

| Repetition | First implementation | Second implementation |
|---:|---|---|
| 1 | Multiprocessing | MPI |
| 2 | MPI | Multiprocessing |
| 3 | Multiprocessing | MPI |
| 4 | MPI | Multiprocessing |
| 5 | Multiprocessing | MPI |

If necessary, divide experiments into smaller paired batches to respect the Slurm time limit, preserving unique repetition numbers and matched allocations.

The existing independent submission wrappers do not implement this controlled comparison. Prepare and validate a dedicated same-job benchmark procedure before execution.

Record MPI communication overhead, broadcast and gather times, and minimum, mean and maximum rank computation times.

Compare these measurements with multiprocessing worker utilization to investigate the difference between static MPI block assignment and dynamic multiprocessing chunk distribution.

Before using the final MPI results in the report, retain the MPI correctness-check output and confirm equivalence for the rank configurations included in the final comparison.

## 7. Correctness and numerical validation

Correctness must be established before interpreting performance.

The professor independently reproduced the quick start from a fresh clone, obtained identical sequential and parallel results with both kernels, and reported that all 40 tests passed.

Retain this confirmation as preliminary validation and collect dedicated equivalence evidence for the final experimental configurations.

For sequential versus multiprocessing equivalence:

```bash
sbatch slurm/check_equivalence.sh 500
```

For MPI equivalence:

```bash
sbatch slurm/check_mpi_equivalence.sh 500
```

For NumPy equivalence:

```bash
python scripts/check_equivalence.py --scenarios 500 --workers 1 2 4 8 16 32 --kernel numpy
```

The NumPy command must be executed within an appropriate Slurm allocation.

The existing MPI checker covers ranks 1, 2, 4, 8 and 16. Since the performance sweep includes 32 ranks, verify 32-rank correctness separately before relying on its performance result. Extend the correctness checks to the additional 64-worker or rank configurations used in the final experiments.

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
- Require five unique repetitions per configuration, or more.
- Require a consistent seed and workload within each configuration.
- Check for empty or invalid timing fields.
- Confirm elapsed time is not smaller than the measured components.
- Verify that all rows in a scaling experiment use the intended node and code version.
- Verify the logical CPU allocation and physical-core configuration.
- Inspect node load and flag unusually noisy runs.

The existing `scripts/validate_timings.py` checks schema, numeric fields, repetition uniqueness, minimum repetitions and seed consistency. It does not independently enforce node consistency, so inspect the `node` column separately. Treat insufficient-repetition and mixed-commit warnings as issues requiring review before accepting final results.

## 8. Timing and comparison protocol

Use the median of at least five repetitions as the main reported runtime. Also report minimum, maximum and spread.

```text
spread (%) = (maximum elapsed time - minimum elapsed time) / median elapsed time × 100
```

For strong scaling:

```text
speedup(p) = median pure sequential runtime / median runtime at p workers or ranks

efficiency(p) = speedup(p) / p
```

Following the professor's feedback, use the pure sequential Python implementation as the common speedup reference for multiprocessing, NumPy and MPI.

For the preliminary 100,000-scenario results, the sequential reference is approximately 582.16 seconds. For the final experiments, use the new measured sequential median for the validated final workload.

Report the overhead of the one-worker multiprocessing implementation separately:

```text
pool overhead (s) = median pool(1) runtime - median sequential runtime

pool overhead (%) = pool overhead (s) / median sequential runtime × 100
```

This measures the net overhead of the one-worker multiprocessing execution path, rather than process startup alone. Use the separately recorded pool startup time to investigate that component.

For NumPy, distinguish overall speedup relative to sequential Python from scaling within the NumPy process pool.

For weak scaling, report elapsed time against worker count and total scenarios. Discuss whether runtime remains approximately stable as workload and resources increase proportionally.

Weak-scaling efficiency may additionally be reported as:

```text
weak-scaling efficiency(p) = T_weak(1) / T_weak(p)
```

Interleave repetitions where feasible. If repetitions are executed back to back within one allocation, disclose this in the report, since their spread may not represent variability across independent allocations.

Ensure comparable timing boundaries between implementations. The current MPI elapsed time excludes launcher startup, while multiprocessing timing includes internal pool startup. Record these differences and, where feasible, measure complete execution wall time separately.

Do not mix different nodes or code versions without explicitly identifying the limitation. Include node load and Git commit in result tables or accompanying metadata.

## 9. Smoke tests and execution order

### Experiment E — Chunk size and worker utilization

**Status: Planned following the professor's feedback.**

The preliminary multiprocessing results show a drop in efficiency from eight workers onward. The professor identified potential load imbalance during the final round of chunks and the absence of worker CPU pinning as explanations to investigate.

The current multiprocessing implementation uses four chunks per worker by default.

Test the following configurations:

| Workers | Chunks per worker |
|---:|---|
| 8 | 1, 4, 16, 64 |
| 16 | 1, 4, 16, 64 |
| 32 | 1, 4, 16, 64 |

These worker counts are proposed because the efficiency drop becomes visible from eight workers onward.

Keep the workload, seed, kernel, node and CPU allocation consistent when comparing chunk configurations at the same worker count.

Record:
- Total elapsed time.
- Number of chunks and scenarios processed by each worker.
- Time each worker spends actively computing chunks.
- Worker identifiers and CPU affinity where available.
- Chunk completion times where practical.

Use these measurements to investigate differences in worker utilization, idle time, scheduling overhead and tail load imbalance.

Smaller chunks may improve load balancing but increase scheduling overhead. Larger chunks may reduce scheduling overhead but leave fewer opportunities to redistribute work.

Where feasible, compare pinned and unpinned workers while keeping other conditions constant. Compare the findings with MPI's static block assignment and pinned ranks.

The multiprocessing driver already supports `--chunks-per-worker`, but the current benchmark runner does not forward this option. Extend the benchmark pipeline and add worker busy-time logging before running the experiment.

Record the chunk configuration in the timing metadata or use separate CSV files for different chunk configurations. The current timing validator does not distinguish chunk-size configurations.

Check whether the instrumentation itself introduces measurable overhead.

Treat load imbalance and CPU affinity as hypotheses until supported by the experimental results.

### Smoke tests

Before each full new sweep:

1. Confirm the working tree is clean and record the Git commit.
2. Confirm the selected node is available.
3. Run a small smoke test, for example 2,000 scenarios and one or two repetitions.
4. Confirm the output CSV schema, kernel, node, commit and job metadata.
5. Run correctness and timing validation.
6. Submit the full experiment only after the smoke test succeeds.

Recommended order:

1. Confirm the revised experiment matrix and responsibilities.
2. Validate the final sequential workload.
3. Prepare and validate the hyperthreading, chunk-size and same-job benchmarking adjustments.
4. Complete the required equivalence checks.
5. Conduct the chunk-size and worker-utilization investigation.
6. Conduct the coordinated final Python multiprocessing and MPI strong-scaling measurements.
7. NumPy multiprocessing smoke test and strong-scaling sweep.
8. Weak-scaling smoke test and sweep.
9. Validate, archive and analyze the final measurements.

Independent experiments may proceed in parallel where their prerequisites and available cluster resources permit.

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

Preserve the accepted preliminary timing CSVs and use distinct filenames for final experiments.

Proposed additional output files include:

| Experiment | Output file |
|---|---|
| Final sequential and Python multiprocessing | `final_python_scaling.csv` |
| Final NumPy | `final_numpy_scaling.csv` |
| Final MPI | `final_mpi_scaling.csv` |
| Weak scaling | `weak_scaling_haskell.csv` |
| Chunk-size investigation | `final_chunk_scaling.csv` |
| Worker utilization | `final_worker_utilization.csv` |

The chunk-size output must distinguish chunk configurations and affinity settings.

Every final result must be traceable to:
- Dataset and scenario count.
- Seed and scenario-ID convention.
- Implementation, kernel and worker/rank count.
- Repetition number.
- Git commit.
- Node and Slurm job ID.
- Logical CPU allocation and physical-core configuration.
- Chunk configuration, where applicable.
- Timing fields and node load.

## 11. Proposed ownership and team decisions

The following is the proposed allocation of responsibilities. The team should assign a person to each role during review; authorship of an existing file does not automatically imply responsibility for running or validating an experiment.

| Work item | Proposed responsible role | Required output |
|---|---|---|
| Final sequential and multiprocessing sweep | Python benchmark operator | Validated sequential workload, completed timing CSV and validation summary |
| NumPy benchmark smoke test and strong-scaling sweep | NumPy benchmark operator | Dedicated equivalence evidence, smoke-test evidence, completed timing CSV and validation summary |
| Weak-scaling runs | Weak-scaling operator | Completed timing CSV, configuration record and validation summary |
| Final MPI correctness and same-job comparison | MPI benchmark operator | Correctness-test output, controlled comparison and verified MPI results |
| Chunk-size and worker-utilization investigation | Load-balancing experiment operator | Chunk-size timings, worker utilization logs and interpretation |
| Timing validation and plots | Results analyst | Validated CSVs, summary statistics and scaling plots |
| Final comparison and report integration | Report integrator | Comparison of Python, NumPy and MPI results, with limitations clearly stated |

### Proposed configuration decisions

| Decision | Proposal | Reason |
|---|---|---|
| HPC node | Use `haskell` for the planned runs | Keeps the planned experiments on the same designated node |
| Repetitions | At least five repetitions per configuration | Provides a consistent basis for median and variability summaries |
| Final strong-scaling workload | Approximately 110,000 scenarios, subject to sequential validation | Satisfies the required sequential median above 600 seconds |
| NumPy strong scaling | Validated final workload; workers 1, 2, 4, 8, 16 and 32 | Matches the final Python strong-scaling workload |
| Weak scaling | 3,125 scenarios per worker on average; workers 1, 2, 4, 8, 16 and 32 | Keeps workload per worker constant while total workload increases |
| Hyperthreading | 64 workers on 64 logical CPUs | Investigates performance beyond one worker per physical core |
| MPI results | Preserve the historical sweep and perform final controlled measurements | Retains preliminary evidence while satisfying the professor's feedback |
| MPI-versus-multiprocessing comparison | Execute paired runs within the same Slurm job | Reduces differences in experimental conditions |
| Speedup baseline | Pure sequential Python median | Uses a consistent reference across implementations |
| Chunk-size investigation | Test 1, 4, 16 and 64 chunks per worker | Investigates load imbalance and scheduling overhead |
| Execution order | Validate baseline, prepare changes, run smoke tests and equivalence checks, execute experiments, validate and archive results | Detects configuration problems before longer jobs and makes validation part of the workflow |
| Result storage | Keep raw run outputs and logs under `results/` and `logs/`; archive validated CSVs under `docs/timings/` | Separates temporary execution output from reproducible project evidence |

### Decisions for team review

The team is asked to confirm or amend the proposed configurations, assign a person to each responsibility above, confirm availability of `haskell` and the required Slurm resources, and approve the execution order.

Any change to workload size, worker counts, repetitions, node, or software configuration must be recorded in the matrix before the corresponding benchmark is run.

Coordinate the final Python and MPI experiments to avoid duplicate benchmark execution. Individual task owners and reviewers are maintained in the project task board.

The additional experiments requested by the professor must be completed before December 15. The November 30 presentation submission deadline remains unchanged unless the professor confirms otherwise.

Use verified available results in the presentation and clearly distinguish preliminary findings from pending measurements. Include the railway network visualization and representative disruption to support the business explanation.

## 12. Limitations

- Historical Python multiprocessing and MPI measurements were taken on different days.
- Historical MPI rows share the same node, commit, seed, kernel and repetition count, but the original wrapper did not enforce node pinning.
- The proposed final workload must be validated through pure sequential measurements.
- The final strong-scaling, NumPy, weak-scaling and chunk-size experiments remain planned until their results are recorded and validated.
- The weak-scaling workload of 3,125 average scenarios per worker is an experimental choice based on the 32-worker strong-scaling workload.
- Shared-node load can affect timing. Record it and interpret outliers cautiously.
- Back-to-back repetitions within one allocation may underestimate variability across independent allocations.
- Hyperthreads share physical-core resources and should not be interpreted as additional physical cores.
- CPU allocation does not automatically guarantee individual worker pinning.
- Timing boundaries and instrumentation overhead must be considered when comparing implementations.
- The proposed explanation for the multiprocessing efficiency drop must be tested rather than presented as a confirmed cause.
- This matrix does not authorize or submit HPC jobs. Team review and confirmation of cluster availability are required first.

## 13. AI Use and Acknowledgement


## 13. AI USE AND REFERENCES

ChatGPT (OpenAI) was used as an AI assistance tool to support the organization of the experiment matrix, clarify benchmarking procedures, and improve the documentation of the HPC experiment protocol.

The proposed configurations, commands, comparisons and explanations were reviewed and adapted by the student to reflect the project's implementation, available benchmark results and course requirements. The final document and its technical content remain subject to verification and validation by the project team.

Additionally, ChatGPT (OpenAI) was used to assist with revising the experiment matrix following the professor's progress-review feedback, while preserving the original structure and valid methodological decisions.

Prompts included requests to:

- Compare the original experiment matrix with the professor's feedback.
- Identify necessary changes to workload selection, CPU allocation and experimental configurations.
- Clarify speedup calculations, parallel efficiency and multiprocessing overhead.
- Review the proposed methodology against the existing benchmark scripts.

The revised experimental protocol remains subject to team review and experimental validation.

**References**

- Matteo Turilli, *Operating Systems and Parallel Computing Group Assignment: Parallel Data Analytics on the HPC Cluster*.
- Professor Turilli's feedback on the November 17 progress review.
- [Benchmarking methodology](benchmarking.md)
- [MPI implementation and preliminary results](README_mpi.md)
- [Timing CSV specification](timing_schema.md)
- [Benchmark runner](../scripts/run_benchmark.py)
- [Python strong-scaling measurements](timings/strong_scaling_haskell.csv)
- [MPI scaling measurements](timings/mpi_scaling_haskell.csv)



