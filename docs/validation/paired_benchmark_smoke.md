# Paired Benchmark Validation — 5 December 2026

## Purpose

Following the professor's feedback, we created `slurm/paired_benchmark.sh` to run multiprocessing and MPI within the same Slurm job. This allows us to compare both implementations under more similar conditions instead of running separate benchmarks at different times.

## Smoke Tests

Before running the full experiments with 110,000 scenarios, we tested the script with 2,000 scenarios on `haskell`, using the Python kernel and seed 42.

| Job ID | Workers / ranks | Logical CPUs | Repetitions per method | Job duration | Result |
|---|---:|---:|---:|---:|---|
| 42902 | 2 | 4 | 2 | 34 s | Completed with CPU allocation warning |
| 42905 | 2 | 4 | 2 | 34 s | Warning resolved |
| 42906 | 32 | 64 | 1 | 15 s | Maximum CPU allocation tested |
| 42945 | 2 | 4 | 2 | 34 s | Wall-clock timing tested |

All four jobs completed successfully with exit code `0:0`.

## Problems and Changes

### CPU allocation

In the first test, we requested two logical CPUs per Slurm task. MPI worked correctly, but Slurm returned a warning when multiprocessing requested access to all four CPUs through a single task.

We fixed this by requesting the full CPU allocation as one task and then using `srun` to distribute the CPUs according to each implementation.

We tested this again with 2 and 32 workers. Both jobs completed without the warning, and the CPU binding masks showed that multiprocessing and MPI had access to the same set of CPUs.

### Execution order

We alternate the order of the implementations between repetitions:

- Odd repetitions: multiprocessing first, then MPI.
- Even repetitions: MPI first, then multiprocessing.

This reduces the risk of one implementation consistently benefiting from running first.

### Preemption

After experiencing preemption during our sequential benchmark, we decided to save the timing files separately for each job and restart attempt.

This allows us to preserve completed measurements and identify duplicate repetitions if Slurm restarts a job. The script does not automatically resume unfinished repetitions, and we have not yet tested it during an actual preemption.

### Timing

During the tests, we noticed that the internal MPI timer does not include the time needed to launch the MPI processes, whereas the multiprocessing timer includes pool startup.

To make the comparison more consistent, we added an external timer around both `srun` commands. We keep the original internal timings and save the wall-clock measurements in a separate CSV.

## Wall-Clock Timing Test

The last smoke test (job 42945) produced the following results:

| Repetition | Multiprocessing | MPI |
|---|---:|---:|
| 1 | 7.94 s | 8.66 s |
| 2 | 7.81 s | 8.78 s |
| Median | 7.88 s | 8.72 s |

Interestingly, MPI had a slightly shorter internal execution time but took longer when we included the launcher overhead.

These results show why it is important to use comparable timing boundaries. However, they are only smoke test results and should not be used to draw conclusions about the performance of either implementation at full workload size.

## Next Steps

- Run the final benchmarks with 110,000 scenarios and at least five repetitions per configuration.
- Check the CPU allocations, node load, timing files and completed repetitions.
- Use the paired results for both the final strong-scaling analysis and the MPI comparison.

## Experimental Evidence

- [Paired benchmark script](../../slurm/paired_benchmark.sh)
- [Smoke test logs, timing CSVs and Slurm accounting records](paired_smoke/)

## AI USE AND REFERENCES

We developed the paired benchmark script and its documentation with support from ChatGPT (OpenAI, https://chatgpt.com/). ChatGPT helped us understand the technical concepts, reason through the code changes and troubleshoot issues, and parts of the code and text started from its suggestions. We adapted that material, ran the benchmark on the cluster and validated the experimental results ourselves.

Prompts included requests to:

- Guide us through the implementation of a combined multiprocessing and MPI benchmark.
- Help us understand Slurm CPU allocation, affinity and preemption.
- Guide us through the implementation of changes to preserve timing measurements and ensure comparable execution times.
- Guide us step by step through the smoke tests and help us interpret the results.
- Review the code and documentation for correctness, simplicity and readability.

We tested the suggested changes on the University HPC cluster and validated their behavior using the corresponding timing measurements and Slurm logs.

**References**

- Matteo Turilli, *Operating Systems and Parallel Computing Group Assignment: Parallel Data Analytics on the HPC Cluster*.
- [Final HPC experiment matrix](../experiment_matrix_nov30.md)
- [Benchmarking methodology](../benchmarking.md)
- [Sequential baseline validation](sequential_baseline_110000.md)