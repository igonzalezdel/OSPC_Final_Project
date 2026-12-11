
# Technical Documentation

This directory contains the technical documentation for our railway disruption simulation project, including implementation details, HPC experiments, performance measurements, and validation.

For the project overview, setup instructions, and reproducible execution workflow, see the [main README](../README.md).

## 1. Simulation and Implementation

These documents explain how the railway simulation works and how the sequential and parallel implementations are structured.

| Document | Description |
|---|---|
| [Railway Data Interface](interface.md) | Defines the common data structures, disruption scenarios, simulation outputs, and metrics used across the project. |
| [Sequential Monte Carlo Simulation](README_montecarlo.md) | Explains the sequential simulation, scenario processing, algorithm, output metrics, and implementation decisions. |
| [Parallel Implementation](README_parallel.md) | Describes the multiprocessing approach, worker allocation, correctness considerations, and execution workflow. |

## 2. HPC and Performance Analysis

These documents explain how performance experiments are executed on the University's HPC cluster and how their results are recorded and interpreted.

| Document | Description |
|---|---|
| [Benchmarking](benchmarking.md) | Documents the benchmark scripts, Slurm execution workflow, timing collection, and validation of measurements. |
| [Timing CSV Schema](timing_schema.md) | Defines the timing fields, experiment configurations, and metadata recorded to support reproducibility. |
| [Baseline Profiling](profiling/profiling.md) | Presents the sequential baseline, profiling measurements, and rationale for the selected experiment size. |
| [Timing Evidence Index](timings/README.md) | Lists every HPC timing dataset, its Slurm jobs and analysis, and separates the final evidence from pilot and historical data. |

### Final Results (December 2026)

This table was drafted with assistance from Claude (Anthropic); the team checked every link.

| Document | Description |
|---|---|
| [Final sequential baseline](validation/sequential_workload_validation_43417.md) | Job 43417: five sequential runs of 110,000 scenarios (median 658.50 s elapsed, 658.23 s compute), the denominator for all final speedups. Data: [final_sequential_validation.csv](timings/final_sequential_validation.csv). |
| [Paired MPI and multiprocessing comparison](paired_mpi_multiprocessing_results.md) | Final strong scaling, 1–64 workers, 110,000 scenarios: both implementations in the same Slurm job. |
| [Amdahl, Karp–Flatt and overhead analysis](amdahl_analysis.md) | Fitted serial fractions, per-worker serial fraction, start-up overhead model, resource cost and 64-worker interpretation. |
| [NumPy vectorization](numpy_scaling.md) | NumPy kernel against Python, 1–32 workers, compared with the final sequential baseline. |
| [Weak scaling](weak_scaling.md) | Unpinned (30 Nov) and pinned (9 Dec) campaigns, 3,125 scenarios per worker. |
| [Chunk size and CPU affinity (Experiment E)](chunk_affinity_experiment.md) | Why workers are pinned and why the final runs keep 4 chunks per worker. |
| [Which connections matter most](link_criticality.md) | Ranking of the 63 connections by passenger impact (single closures and Monte Carlo attribution). |
| [Final pool configuration check](validation/final_pool_config_check.md) | Equivalence check with the final pool settings, and the 64-worker start-up issue. |
| [Fresh-clone check](fresh_clone_guide.md) | How to verify the whole pipeline from a new clone, and the recorded results. |
| [Timing evidence index](timings/README.md) | Which CSV file and Slurm jobs support each final result, and which files are pilots or historical. |

An earlier sequential baseline, `results/timings/sequential_campaign.csv` (job 42954, 5 Dec), is kept for the record. It is not the final denominator; the final one is job 43417.

### Strong-Scaling Results (preliminary, 17 Nov checkpoint)

The initial strong-scaling experiment (before CPU pinning; superseded by the paired comparison above) uses a fixed workload of 100,000 simulation scenarios, with five repetitions per configuration and worker counts of 1, 2, 4, 8, 16, and 32.

The measurements were collected on the same HPC node (`haskell`).

- [Strong-scaling plots](plots/strong_scaling_elapsed_s.png) — measured versus ideal speedup and parallel efficiency.
- [Scaling summary CSV](plots/strong_scaling_elapsed_s.csv) — median runtimes, min–max variation, speedup, and efficiency.
- [Raw benchmark measurements](timings/strong_scaling_haskell.csv) — the underlying HPC timing records.
- [Plotting script](../scripts/plot_scaling.py) — generates the figures and summary CSV from the recorded measurements.
- [Scaling interpretation](scaling_interpretation.md) — Amdahl model compared with the measured speedup, measured overhead, and the wall-time versus allocated core-time trade-off.
- [Amdahl comparison plot](plots/strong_scaling_elapsed_s_amdahl.png) — measured, ideal and Amdahl-predicted speedup and efficiency.

Speedup is calculated relative to the one-worker multiprocessing baseline. The figures illustrate how performance changes as additional workers are allocated to the same workload.

### Weak-Scaling Results

The weak-scaling experiment keeps about 3,125 scenarios per worker while increasing the workers from 1 to 32 (3,125 to 100,000 scenarios), with five repetitions per configuration on `haskell`.

- [Weak-scaling results and interpretation](weak_scaling.md)
- [Weak-scaling plot](plots/weak_scaling_elapsed_s.png) — elapsed time against workers with the constant ideal line, and weak-scaling efficiency.
- [Raw weak-scaling measurements](timings/weak_scaling_haskell.csv)
- [Pinned weak-scaling measurements](timings/weak_scaling_pinned_haskell.csv) and [plot](plots/weak_pinned/weak_scaling_elapsed_s.png) (9 Dec)
- [Weak-scaling plotting script](../scripts/plot_weak_scaling.py)

## 3. Validation and Reproducibility

These resources document the checks performed to verify that the implementations execute correctly and produce comparable results.

| Document | Description |
|---|---|
| [Checkpoint Validation](validation/checkpoint_smoke_test.md) | Records small-scale sequential and multiprocessing equivalence checks and successful Slurm execution evidence. |
| [Paired MPI and Multiprocessing Comparison](paired_mpi_multiprocessing_results.md) | Compares MPI and multiprocessing in the same Slurm job at 110,000 scenarios: compute time, speedup, efficiency and communication. |
| [MPI Implementation](README_mpi.md) | Describes the MPI version: ranks, scenario partitioning, broadcast and gather, and how to run it. |
| [Experiment Matrix (historical plan)](experiment_matrix_nov30.md) | The HPC experiments as planned on 30 Nov. Kept as a historical plan; the final results are in the Final Results table above. |
| [Running from a Fresh Clone](fresh_clone_guide.md) | Steps and an automatic script to check that the project runs from a new clone on the cluster. |
| [Project Tests](../tests/) | Contains tests for the simulation, data, scenarios, and parallel implementation. |

## 4. Repository Navigation

The main project components are organized as follows:

| Directory | Purpose |
|---|---|
| [`data/`](../data/) | Railway network, passenger demand data, source information, and assumptions. |
| [`src/`](../src/) | Sequential and parallel simulation implementations. |
| [`scripts/`](../scripts/) | Benchmarking, profiling, plotting, validation, and dataset preparation utilities. |
| [`slurm/`](../slurm/) | HPC batch-job scripts and execution configurations. |
| [`tests/`](../tests/) | Correctness and reproducibility tests. |
| [`mpi_check/`](../mpi_check/) | MPI environment setup and verification on the HPC cluster. |

The root [`report.md`](../report.md) is Helen's contribution note (NumPy implementation, scenario generation and data loading). It is not the final project report, which is submitted separately as a PDF.

## AI USE AND REFERENCES

This documentation index was prepared with assistance from ChatGPT (OpenAI).

We used ChatGPT to review the repository organization, improve documentation clarity, and structure the available technical resources so that the project's implementation, experiments, and results are easier to navigate.

Prompts included requests to:

- Review the GitHub repository structure and documentation organization
- Suggest improvements to README files and repository navigation
- Organize and refine the documentation index for clarity and consistency
- Verify references against the existing project files

The documentation links and descriptions were reviewed against the existing repository.

The final sequential baseline row, the timing evidence index links, the historical labels and the `report.md` note were added with assistance from Claude (Anthropic, https://claude.ai), which helped with the wording; the links and job numbers were checked against the repository.

**References**

- [Main project README](../README.md)
- [Railway Data Interface](interface.md)
- [Sequential Monte Carlo Simulation](README_montecarlo.md)
- [Parallel Implementation](README_parallel.md)
- [Benchmarking](benchmarking.md)
- [Timing CSV Schema](timing_schema.md)
- [Baseline Profiling](profiling/profiling.md)
- [Checkpoint Validation](validation/checkpoint_smoke_test.md)
