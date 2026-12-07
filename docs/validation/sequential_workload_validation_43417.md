# Sequential workload validation (6–7 Dec 2026)

## Purpose

Validate a final scenario count for the railway strong-scaling experiments.

The professor's requirement is that the median of at least five pure sequential runs must be strictly greater than 600 seconds. The historical 100,000-scenario median was approximately 582.16 seconds, so 110,000 scenarios was selected as the initial candidate for validation.

## Slurm allocation and configuration

| Setting | Value |
|---|---|
| Job ID | 43417 |
| Node | haskell |
| Requested CPUs | 2 logical CPUs |
| Requested memory | 16 GB |
| Time limit | 2 hours |
| Git commit | `9e6ff7e` |
| Implementation | Sequential |
| Kernel | Python |
| Dataset | Madrid Cercanías, 60 busiest stations |
| Scenarios | 110,000 |
| Seed | 42 |
| Repetitions | 5 |
| Result | Successful |

## Measured results

The five repetitions recorded the following elapsed times:

| Repetition | Elapsed time (s) | Compute time (s) | Node load (1 min) |
|---:|---:|---:|---:|
| 1 | 693.4562 | 693.1509 | 7.63 |
| 2 | 661.0872 | 660.8177 | 8.30 |
| 3 | 656.5027 | 656.2315 | 14.49 |
| 4 | 658.4974 | 658.2329 | 15.31 |
| 5 | 654.7503 | 654.4888 | 10.63 |

| Statistic | Elapsed time |
|---|---:|
| Minimum | 654.7503 s |
| Median | 658.4974 s |
| Maximum | 693.4562 s |

The median is approximately 10 minutes 58.5 seconds, exceeding the required 600-second threshold by 58.4974 seconds.

The first repetition was slower than the remaining four. It has been retained because all five runs completed successfully under the same Slurm job and configuration. No measurements were discarded.

## Decision

The five-run sequential validation satisfies the professor's requirement.

The final workload for the corresponding strong-scaling experiments is therefore established as:

**N_FINAL = 110,000 scenarios.**

This scenario count must be kept constant across comparable strong-scaling configurations. The sequential median of 658.4974 seconds is the reference baseline for calculating speedup and parallel efficiency.

The raw timing data are archived in:

- `docs/timings/final_sequential_validation.csv`

The original generated CSV is also retained in:

- `results/timings/final_sequential_validation.csv`

## Limitations

Haskell is a shared compute node. The job completed successfully, but other users' workloads may have influenced runtime variation. Node load was recorded for each repetition.

These results validate the workload threshold; they do not establish parallel performance or guarantee identical timings in future experiments.

## AI Use and Acknowledgement

ChatGPT (OpenAI) assisted with interpreting the benchmark results and drafting this validation report. The author reviewed the measurements, checked the archived CSV against the original, and reviewed and adapted the documentation.
