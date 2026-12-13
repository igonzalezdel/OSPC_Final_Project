# Timing Data: Evidence Index

This folder holds the raw timing CSVs from the HPC cluster. Every file is kept as it was recorded. The tables below show which files the final results use and which are earlier or pilot data kept for the record. Column definitions are in [../timing_schema.md](../timing_schema.md) and [../benchmarking.md](../benchmarking.md).

All final runs used the `haskell` node, seed 42 and the Madrid Cercanías data (60 stations).

## Final evidence (used in the final results)

| Result | Data | Slurm jobs | Analysis, plots and scripts |
|---|---|---|---|
| Sequential baseline, 110,000 scenarios (the denominator for all final speedups) | [final_sequential_validation.csv](final_sequential_validation.csv) | 43417 | [../validation/sequential_workload_validation_43417.md](../validation/sequential_workload_validation_43417.md) |
| Paired MPI and multiprocessing strong scaling, 1–64 workers, 110,000 scenarios | [paired_campaign_summary.csv](paired_campaign_summary.csv), [paired_campaign_repetitions.csv](paired_campaign_repetitions.csv), per-job CSVs in [paired_raw/](paired_raw/) | 43421, 43460, 43482, 43488, 43499, 43517, 43865 | [../paired_mpi_multiprocessing_results.md](../paired_mpi_multiprocessing_results.md); [analyze_paired_comparison.py](../../scripts/analyze_paired_comparison.py), [plot_paired_comparison.py](../../scripts/plot_paired_comparison.py) |
| NumPy kernel, 1–32 workers, 110,000 scenarios | [final_numpy_scaling_v2.csv](final_numpy_scaling_v2.csv) | 43173–43178 | [../numpy_scaling.md](../numpy_scaling.md) |
| Weak scaling with pinned workers, 3,125 scenarios per worker | [weak_scaling_pinned_haskell.csv](weak_scaling_pinned_haskell.csv) | 44150–44155 | [../weak_scaling.md](../weak_scaling.md), [plot](../plots/weak_pinned/weak_scaling_elapsed_s.png); [plot_weak_scaling.py](../../scripts/plot_weak_scaling.py) |
| Chunk size and CPU affinity (Experiment E) | [chunk_experiment/runs.csv](chunk_experiment/runs.csv), [chunk_experiment/summary.csv](chunk_experiment/summary.csv), per-chunk records [chunk_experiment/chunks.csv.gz](chunk_experiment/chunks.csv.gz) | 42386–42388 | [../chunk_affinity_experiment.md](../chunk_affinity_experiment.md); [analyze_chunk_experiment.py](../../scripts/analyze_chunk_experiment.py) |
| Amdahl, Karp–Flatt and overhead analysis (derived from the files above) | [amdahl_summary.csv](amdahl_summary.csv), [amdahl_fits.csv](amdahl_fits.csv), [amdahl_crosscheck.csv](amdahl_crosscheck.csv), [amdahl_numpy_weak.csv](amdahl_numpy_weak.csv) | | [../amdahl_analysis.md](../amdahl_analysis.md); [analyze_amdahl.py](../../scripts/analyze_amdahl.py) |
| Link criticality (which connections matter most) | [../link_criticality/link_criticality.csv](../link_criticality/link_criticality.csv) | | [../link_criticality.md](../link_criticality.md); [link_criticality.py](../../scripts/link_criticality.py) |

## Earlier, pilot and historical data (kept for the record, not used for the final results)

| Data | What it is |
|---|---|
| [weak_scaling_haskell.csv](weak_scaling_haskell.csv) | First weak-scaling campaign, without pinning (30 Nov, jobs 41002–41007). Compared with the pinned campaign in [../weak_scaling.md](../weak_scaling.md). |
| [strong_scaling_haskell.csv](strong_scaling_haskell.csv) | Preliminary strong-scaling sweep for the 17 Nov checkpoint (100,000 scenarios, no pinning, jobs 30693–30699). Its speedups use the one-worker pool as the denominator, not the sequential program. |
| [mpi_scaling_haskell.csv](mpi_scaling_haskell.csv) | Preliminary MPI sweep (100,000 scenarios, 15 Nov, jobs 30307–30312). Replaced by the paired campaign. |
| [final_numpy_scaling.csv](final_numpy_scaling.csv) | First NumPy sweep (5 Dec, jobs 43046–43051), run under node load 56–64 with inconsistent 2-worker times. Replaced by `final_numpy_scaling_v2.csv`; see [../numpy_scaling.md](../numpy_scaling.md). |
| [final_numpy_w2_rerun.csv](final_numpy_w2_rerun.csv) | 2-worker NumPy rerun (job 43170), used to diagnose the first NumPy sweep. |
| [pilot_sequential_110000_job42251.csv](pilot_sequential_110000_job42251.csv) | One-run sequential pilot at 110,000 scenarios (4 Dec, job 42251). |
| [sequential_110000_job42756_raw.csv](sequential_110000_job42756_raw.csv) | Earlier sequential campaign (5 Dec, job 42756), partly under high node load; see [../validation/sequential_baseline_110000.md](../validation/sequential_baseline_110000.md). |
| [strong_scaling.csv](strong_scaling.csv) | Early test sweep that mixes three nodes (`fortran`, `haskell`, `julia`; jobs 30135–30141). Do not use. |
| [test.csv](test.csv) | Pipeline smoke test (2,000 scenarios, jobs 30114–30120). Not a performance measurement. |

`results/timings/sequential_campaign.csv` (outside `docs/`) is an earlier sequential baseline at 110,000 scenarios (5 Dec, job 42954). It is not the final denominator; the final one is job 43417 above.

## AI USE AND REFERENCES

The initial draft of this index was developed with assistance from Claude (Anthropic, https://claude.ai). I used Claude to list the files and match them to their Slurm jobs and documents, and to improve the structure and wording. I checked every file name, job number and link against the repository.
