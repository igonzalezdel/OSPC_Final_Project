# Paired MPI and Multiprocessing Performance Comparison

## 1. Objective

This experiment compares the performance and scaling behaviour of the MPI and Python multiprocessing implementations of the railway disruption simulation.

Both implementations were tested using the same workload, random seed, compute node and worker counts. The purpose was to assess their compute performance under comparable conditions, rather than to assume that one parallelisation approach is inherently faster.

## 2. Experimental setup

The paired campaign used the following configuration:

| Parameter | Value |
|---|---|
| Dataset | Madrid Cercanías, 60 stations |
| Scenarios | 110,000 |
| Random seed | 42 |
| Kernel | Python |
| Node | `haskell` |
| Worker/rank counts | 1, 2, 4, 8, 16, 32 |
| Repetitions | 5 per implementation and configuration |
| Sequential baseline | 658.4974 seconds |
| Code commit | `fa71080` |

Each configuration ran both implementations within the same Slurm allocation. The execution order alternated between multiprocessing and MPI across repetitions to reduce systematic ordering effects.

Multiprocessing workers were pinned to physical cores. MPI ranks were launched with core binding. Each worker or rank was allocated two logical CPUs, corresponding to one physical core under the cluster's SMT configuration.

The complete campaign contains six configurations, 30 paired repetitions and 60 implementation runs.

## 3. Measurement methodology

Three timing measurements are distinguished.

- **Compute time:** the measured simulation computation time. For MPI, this is determined by the slowest rank, since the distributed computation cannot finish before that rank.
- **Internal elapsed time:** the elapsed time reported by each implementation. Multiprocessing includes pool startup, whereas the MPI internal timer excludes the external `srun` launcher startup.
- **External wall time:** the time measured around the complete subprocess execution. For MPI, this includes `srun` launcher overhead.

Speedup and parallel efficiency are calculated against the independent sequential baseline:

\[
S(p) = \frac{T_{\mathrm{sequential}}}{T_{\mathrm{parallel}}(p)}
\]

\[
E(p) = \frac{S(p)}{p}
\]

The speedup and efficiency figures in this report use the median compute time for each configuration. They are not calculated against the one-worker parallel result.

## 4. Results

### 4.1 Compute speedup and efficiency

| Workers / ranks | MP speedup | MPI speedup | MP efficiency | MPI efficiency |
|---:|---:|---:|---:|---:|
| 1 | 0.9952× | 0.9920× | 99.52% | 99.20% |
| 2 | 1.9806× | 1.9829× | 99.03% | 99.15% |
| 4 | 3.9353× | 3.8469× | 98.38% | 96.17% |
| 8 | 7.8190× | 7.7960× | 97.74% | 97.45% |
| 16 | 15.5270× | 15.3170× | 97.04% | 95.73% |
| 32 | 30.2263× | 30.2163× | 94.46% | 94.43% |

![Compute speedup comparison](plots/paired_compute_speedup.png)

![Compute efficiency comparison](plots/paired_compute_efficiency.png)

At one worker, neither parallel implementation improves on the sequential baseline. This is consistent with the overhead introduced by parallel execution.

From two workers onwards, both implementations achieve substantial speedups. Their compute performance remains close across the tested configurations.

At 32 workers/ranks, the median compute times are approximately 21.79 seconds for both implementations. Their speedups are almost identical, at approximately 30.2×, with efficiencies just above 94%.

The results indicate that both approaches scale effectively for this workload up to 32 workers/ranks.

### 4.2 Internal elapsed time

| Workers / ranks | MP elapsed median (s) | MPI elapsed median (s) |
|---:|---:|---:|
| 1 | 661.9363 | 663.9602 |
| 2 | 332.7409 | 332.2723 |
| 4 | 167.6947 | 171.3832 |
| 8 | 84.7504 | 84.6556 |
| 16 | 43.2991 | 43.1746 |
| 32 | 23.3971 | 21.9840 |

These values include implementation-specific overheads, but their timing boundaries are not identical. In particular, MPI's internal elapsed time excludes `srun` launcher startup, while multiprocessing's elapsed time includes pool startup.

At 32 workers/ranks, MPI has a lower internal elapsed median, although its compute time is practically identical to multiprocessing. This difference should not be interpreted as a definitive overall performance advantage.

### 4.3 External wall time

| Workers / ranks | MP external median (s) | MPI external median (s) |
|---:|---:|---:|
| 1 | 662.0954 | 666.4533 |
| 2 | 332.8760 | 334.8115 |
| 4 | 167.8390 | 174.5452 |
| 8 | 84.8950 | 89.2113 |
| 16 | 43.4905 | 49.7763 |
| 32 | 23.5366 | 33.9334 |

![External wall-time comparison](plots/paired_external_wall_time.png)

The external MPI wall times are higher in all six configurations. However, the MPI measurement includes the `srun` launcher overhead, while the multiprocessing subprocess does not have an equivalent external launcher. Therefore, these values describe end-to-end execution in this experimental setup, not a pure comparison of the implementations' computation speed.

The difference becomes more noticeable at higher rank counts. It would be misleading to attribute the entire difference to MPI communication or computation.

## 5. MPI communication and rank balance

The median MPI communication times recorded by the campaign are very small:

| Ranks | Median communication time (s) | Median rank imbalance |
|---:|---:|---:|
| 1 | 0.0055 | 0.00% |
| 2 | 0.0077 | 0.36% |
| 4 | 0.0042 | 4.19% |
| 8 | 0.0043 | 3.11% |
| 16 | 0.0048 | 4.67% |
| 32 | 0.0066 | 6.47% |

Communication time remains below 0.008 seconds in all configurations. The measured rank imbalance increases with rank count, reaching a median of 6.47% at 32 ranks.

These measurements suggest that communication overhead is small relative to the computation for this workload. Rank imbalance is present, but does not prevent MPI from achieving high compute efficiency.

## 6. Experimental limitations

The cluster node was shared with other users during the campaign. System load varied between repetitions and configurations. No repetitions were discarded solely because their timings were higher.

This means that some timing variation may reflect external system activity rather than differences in the implementations.

The external wall-time comparison also has an important limitation: MPI includes `srun` launcher startup, whereas the multiprocessing measurement does not include an equivalent launcher.

A 64-worker configuration using 64 logical CPUs was considered but not executed. Unlike the configurations tested here, it would place two workers on the two SMT threads of each physical core. Given the shared HPC environment and the risk of increasing CPU contention for other users, we limited the controlled comparison to 32 workers/ranks. Consequently, no conclusions about performance beyond 32 workers/ranks are drawn.

Finally, the experiment covers one dataset, one scenario count, one random seed and the Python kernel. The results should not be generalized to all workloads or to the NumPy implementation.

## 7. Conclusions

The paired campaign shows that MPI and Python multiprocessing achieve very similar compute performance for the tested railway simulation.

Both approaches scale nearly linearly up to 32 workers/ranks, retaining approximately 94% compute efficiency at the highest configuration.

MPI communication time is negligible compared with the total computation time in these experiments. The measured rank imbalance increases at higher rank counts but remains compatible with strong overall scaling.

Although external MPI wall time is higher, this comparison includes additional `srun` launcher overhead and should not be used alone to conclude that MPI is computationally slower.

Overall, the experiment demonstrates that both parallelisation approaches are effective for this workload. The choice between them should also consider implementation complexity, distributed-memory requirements and the intended computing environment.

## 8. Reproducibility

The campaign can be inspected using the following files:

- `scripts/run_paired_comparison.py`: executes paired repetitions.
- `slurm/paired_comparison.sh`: Slurm wrapper for each configuration.
- `scripts/analyze_paired_comparison.py`: validates and consolidates campaign results.
- `scripts/plot_paired_comparison.py`: generates the three comparison plots.
- `docs/timings/paired_campaign_summary.csv`: consolidated configuration-level results.
- `docs/timings/paired_campaign_repetitions.csv`: repetition-level results.

The original per-job timing CSV files are retained under `results/timings/` on the cluster. The consolidated CSV files in `docs/timings/` are the tracked copies used by this report.

## AI Use and Acknowledgement

ChatGPT (OpenAI) assisted with structuring the experimental analysis, checking performance calculations, interpreting the timing measurements and drafting this report. The author reviewed and adapted the content against the project's scripts, CSV measurements and experiment records.
