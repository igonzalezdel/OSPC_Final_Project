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
| Worker/rank counts | 1, 2, 4, 8, 16, 32 (one physical core each); 64 (one logical CPU each, 32 physical cores) |
| Repetitions | 5 per implementation and configuration |
| Sequential baseline | compute 658.2329 s, elapsed 658.4974 s (job 43417, median of 5) |
| Code commit | `fa71080` (1-32 workers), `8840ac8` (64 workers) |

Each configuration ran both implementations within the same Slurm allocation. The execution order alternated between multiprocessing and MPI across repetitions to reduce systematic ordering effects.

Multiprocessing workers were pinned to physical cores. MPI ranks were launched with core binding. Each worker or rank was allocated two logical CPUs, corresponding to one physical core under the cluster's SMT configuration.

The complete campaign contains seven configurations, 35 paired repetitions and 70 implementation runs. The 64-worker configuration (job 43865, 8 Dec 2026) used 64 logical CPUs on 32 physical cores: each multiprocessing worker was pinned to one logical CPU (`--pin`) and each MPI rank was bound to one hardware thread (`srun --cpu-bind=threads`), so two workers share every physical core. Before the benchmark, MPI with 64 ranks was checked against the sequential program on 500 scenarios (job 43864, bit-identical, `validation/mpi_equivalence_64ranks_43864.out`); the 64-worker pool was checked in job 42437 (`ht64_equiv_42437.out`), which used the earlier, unpinned pool configuration. The exact pinned 64-worker pool used in this benchmark has no direct equivalence evidence: its check failed at worker start-up (jobs 43896 to 43899 on 8 Dec and job 46037 on 14 Dec, see [validation/final_pool_config_check.md](validation/final_pool_config_check.md)), so no outputs were compared.

## 3. Measurement methodology

Three timing measurements are distinguished.

- **Compute time:** the measured simulation computation time. For MPI, this is determined by the slowest rank, since the distributed computation cannot finish before that rank.
- **Internal elapsed time:** the elapsed time reported by each implementation. Multiprocessing includes pool startup, whereas the MPI internal timer excludes the external `srun` launcher startup.
- **External wall time:** the time measured around the complete subprocess execution. For MPI, this includes `srun` launcher overhead.

Speedup and parallel efficiency are calculated against the independent sequential baseline, comparing like with like: parallel compute times against the sequential compute median (658.2329 s) and parallel elapsed times against the sequential elapsed median (658.4974 s):

\[
S(p) = \frac{T_{\mathrm{sequential}}}{T_{\mathrm{parallel}}(p)}
\]

\[
E(p) = \frac{S(p)}{\min(p, 32)}
\]

The speedup and efficiency figures in this report use the median compute time for each configuration. They are not calculated against the one-worker parallel result. Efficiency is per physical core: for 64 workers it divides by the 32 physical cores used, so values above 1 show the throughput gained from SMT, not superlinear scaling per worker.

## 4. Results

### 4.1 Compute speedup and efficiency

| Workers / ranks | MP speedup | MPI speedup | MP efficiency | MPI efficiency |
|---:|---:|---:|---:|---:|
| 1 | 0.9948× | 0.9917× | 99.48% | 99.17% |
| 2 | 1.9798× | 1.9821× | 98.99% | 99.11% |
| 4 | 3.9337× | 3.8454× | 98.34% | 96.13% |
| 8 | 7.8158× | 7.7929× | 97.70% | 97.41% |
| 16 | 15.5208× | 15.3109× | 97.01% | 95.69% |
| 32 | 30.2141× | 30.2041× | 94.42% | 94.39% |
| 64 | 37.0506× | 36.5933× | 115.78% | 114.35% |

![Compute speedup comparison](plots/paired_compute_speedup.png)

![Compute efficiency comparison](plots/paired_compute_efficiency.png)

At one worker, neither parallel implementation improves on the sequential baseline. This is consistent with the overhead introduced by parallel execution.

From two workers onwards, both implementations achieve substantial speedups. Their compute performance remains close across the tested configurations.

At 32 workers/ranks, the median compute times are approximately 21.79 seconds for both implementations. Their speedups are almost identical, at approximately 30.2×, with efficiencies just above 94%.

The results indicate that both approaches scale effectively for this workload up to 32 workers/ranks.

### 4.1a 64 workers on 32 physical cores (SMT)

With 64 workers, two workers share each physical core. Median compute time fell from 21.79 s to 17.77 s for multiprocessing (1.23× faster than 32 workers) and from 21.79 s to 17.99 s for MPI (1.21×). Speedup against the sequential compute baseline rose to 37.1× and 36.6×.

This is a throughput gain from simultaneous multithreading (SMT), not a doubling of resources: each worker runs slower when it shares a core (Experiment E measured the same effect for unpinned workers that ended up sharing cores), but the two hardware threads together complete about 23% more work than one thread alone. Per physical core the efficiency is 116% (multiprocessing) and 114% (MPI); per worker it is 58% and 57%.

Overheads also grow. Pool start-up doubled from 1.47 s to 2.83 s, so the multiprocessing elapsed-time speedup (31.8×) is lower than its compute speedup. The 1-minute node load before the 64-worker runs was 46-86, against at most 31 in all 1-32-worker jobs, so the 64-worker gain may be underestimated.

### 4.2 Internal elapsed time

| Workers / ranks | MP elapsed median (s) | MPI elapsed median (s) |
|---:|---:|---:|
| 1 | 661.9363 | 663.9602 |
| 2 | 332.7409 | 332.2723 |
| 4 | 167.6947 | 171.3832 |
| 8 | 84.7504 | 84.6556 |
| 16 | 43.2991 | 43.1746 |
| 32 | 23.3971 | 21.9840 |
| 64 | 20.7341 | 18.2048 |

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
| 64 | 20.8633 | 34.7897 |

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
| 64 | 0.0079 | 7.17% |

Communication time remains below 0.008 seconds in all configurations. The measured rank imbalance increases with rank count, reaching a median of 6.47% at 32 ranks.

These measurements suggest that communication overhead is small relative to the computation for this workload. Rank imbalance is present, but does not prevent MPI from achieving high compute efficiency.

## 6. Experimental limitations

The cluster node was shared with other users during the campaign. System load varied between repetitions and configurations. No repetitions were discarded solely because their timings were higher.

This means that some timing variation may reflect external system activity rather than differences in the implementations.

The external wall-time comparison also has an important limitation: MPI includes `srun` launcher startup, whereas the multiprocessing measurement does not include an equivalent launcher.

The 64-worker configuration was run in a separate job (43865) on a later day, with a different commit (`8840ac8`: the simulation code is unchanged, only the benchmark scripts gained 64-worker support) and a higher node load (46-86). Its multiprocessing/MPI comparison is paired within that job, but its comparison with the 1-32-worker jobs is less controlled than the comparisons among those jobs.

Finally, the experiment covers one dataset, one scenario count, one random seed and the Python kernel. The results should not be generalized to all workloads or to the NumPy implementation.

## 7. Conclusions

The paired campaign shows that MPI and Python multiprocessing achieve very similar compute performance for the tested railway simulation.

Both approaches scale nearly linearly up to 32 workers/ranks, retaining approximately 94% compute efficiency. Running 64 workers on the same 32 physical cores adds about 23% throughput through SMT (compute speedup 37.1× multiprocessing, 36.6× MPI), at the cost of higher start-up overhead.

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
- `docs/timings/paired_raw/`: the original per-job timing CSVs (multiprocessing, MPI and external wall time) for all seven jobs.
- `docs/validation/paired_logs/`: the Slurm output and error logs of the seven jobs.

To rebuild the summary and plots from a fresh clone: `python scripts/analyze_paired_comparison.py`, then `python scripts/plot_paired_comparison.py` (needs matplotlib; on the cluster `module load matplotlib/3.8.2-gfbf-2023b`).

The original per-job timing CSV files are archived in `docs/timings/paired_raw/`; the consolidated CSV files in `docs/timings/` are generated from them.

## AI Use and Acknowledgement

ChatGPT (OpenAI) assisted with structuring the experimental analysis, checking performance calculations, interpreting the timing measurements and drafting this report. The author reviewed and adapted the content against the project's scripts, CSV measurements and experiment records.

During the runs, the author also used ChatGPT (OpenAI, https://chatgpt.com) and Claude (Anthropic, https://claude.ai) as guides: to judge whether a 64-worker run was worth adding, to check whether a slow job was normal, to locate where a failing run stopped and find its underlying cause, and to understand the difference between `--pin` (one logical CPU per worker) and `--pin-workers` (one physical core per worker) when the 64-worker configuration ran in one teammate's jobs but not in another's. One AI explanation, that the failure came from overlapping jobs, was tested on the cluster and proved wrong; Antoni documented the outcome in [final_pool_config_check.md](validation/final_pool_config_check.md). The author ran every job and checked each conclusion against the Slurm logs. Prompts (described; the exact wording was not kept) asked, for example, whether adding 64 workers was worth it, whether a job's run time was normal, where a failing run stopped and what caused it, and how `--pin` and `--pin-workers` differ.
