# Sequential Baseline Validation — 5 December 2026

## Purpose

In our previous strong-scaling experiment, we used 100,000 scenarios and obtained a median sequential runtime of 582.16 seconds, which was below the 600-second requirement specified by the professor.

We therefore increased the workload by 10% to 110,000 scenarios to determine whether this would be sufficient for the final strong-scaling experiments without changing the dataset or the simulation itself.

## Experimental Configuration

| Parameter | Value |
|---|---|
| Node | `haskell` |
| Dataset | Madrid Cercanías, 60 busiest stations |
| Scenarios | 110,000 |
| Seed | 42 |
| Implementation | Sequential Python |
| Workers | 1 |
| Logical CPUs | 2 |
| Physical cores | 1 |
| Slurm time limit | 2 hours |
| Requested repetitions | 5 |

## Benchmark Execution

On 4 December, we ran an initial pilot with 110,000 scenarios using commit `af5d46a`. The execution took 631.72 seconds, suggesting that the new workload was sufficient.

On 5 December, once the updated benchmarking scripts had been merged into `main`, we submitted five sequential repetitions using commit `ec827a6`.

```bash
sbatch --nodelist=haskell --cpus-per-task=2 \
    slurm/benchmark.sh sequential 1 110000 5 "$CSV" python
```

Both benchmarks were run on `haskell` to maintain consistency with our previous experiments. We used a separate CSV for each submission to avoid mixing results.

## Slurm Preemption

During the second benchmark, Slurm interrupted our job after three completed repetitions and automatically restarted it.

| Event | Time (CET) |
|---|---|
| Job started | 13:02:47 |
| Job preempted | 13:39:39 |
| Job restarted | 13:43:48 |
| Job completed | 14:45:31 |

Since our benchmark runner appends each completed repetition to the CSV, the first three measurements were preserved. After restarting, the job ran all five repetitions from the beginning and completed successfully with exit code `0:0`.

As a result, the raw CSV contains eight measurements instead of five.

## Results

| Execution | Job ID | Completed repetitions | Median elapsed (s) | Node load range |
|---|---|---:|---:|---:|
| Initial pilot | 42251 | 1 | 631.72 | 1.43 |
| Before preemption | 42756 | 3 | 660.27 | 4.94–13.58 |
| After restart | 42756 | 5 | 757.37 | 99.85–146.76 |

All nine completed measurements, including the initial pilot, exceeded 600 seconds. We can therefore proceed with 110,000 scenarios as the workload for our final strong-scaling experiments.

## Interpretation and Next Steps

We observed a considerable increase in node load after the job restarted. The median runtime also increased by approximately 14.7%, despite using the same node, code version, dataset, seed and requested CPU allocation.

Since we are working on a shared HPC cluster, other jobs may have affected our measurements. However, node load alone does not tell us whether other processes were competing for our allocated resources.

This is important because comparing a sequential execution under high node load with parallel executions under more favorable conditions could overestimate our speedup.

We have therefore preserved all measurements. Before selecting our final sequential baseline, we need to review the conditions under which the parallel experiments are conducted and determine whether an additional sequential benchmark is necessary.

The raw CSV should not be used directly for the final scaling plots, as repetition numbers 1–3 appear twice due to the restart.

## Experimental Evidence

- [Initial pilot timing CSV](../timings/pilot_sequential_110000_job42251.csv)
- [Raw sequential timing CSV](../timings/sequential_110000_job42756_raw.csv)
- [Benchmark output](benchmark_42756.out)
- [Benchmark error log](benchmark_42756.err)
- [Slurm accounting records](sequential_42756_sacct.txt)

## AI USE AND REFERENCES

ChatGPT (OpenAI, https://chatgpt.com/) was used to assist with planning the sequential benchmark, preparing the Slurm commands, interpreting the results and structuring the documentation.

Prompts included requests to validate the workload size, understand Slurm preemption and automatic restarts, assess experimental comparability and organize the benchmark evidence.

We executed the benchmarks on the University HPC cluster and preserved the original timing measurements and Slurm execution records for verification. The original measurements and available Slurm records have been preserved for verification.

**References**

- Matteo Turilli, *Operating Systems and Parallel Computing Group Assignment: Parallel Data Analytics on the HPC Cluster*.
- [Final HPC experiment matrix](../experiment_matrix_nov30.md)
- [Benchmarking methodology](../benchmarking.md)
- [Timing CSV specification](../timing_schema.md)
- [Previous strong-scaling measurements](../timings/strong_scaling_haskell.csv)