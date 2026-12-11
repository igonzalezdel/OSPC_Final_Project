# Multiprocessing worker CPU pinning validation (5 Dec 2026)

## Purpose

Verify that the optional `--pin-workers` implementation assigns each multiprocessing worker a distinct physical CPU core on the Haskell compute node.

This is a small correctness and configuration diagnostic, not a performance benchmark.

## Slurm allocation

| Setting | Value |
|---|---|
| Job ID | 42880 |
| Node | haskell |
| Requested CPUs | 8 logical CPUs |
| Memory | 8 GB |
| Physical cores available | 4 |
| Workers | 4 |
| Scenarios | 20 |
| Kernel | Python |
| Seed | 42 |
| Slurm CPU binding | `--cpu-bind=cores` |
| Result | Successful |

## Worker CPU affinity

The generated `summary.json` recorded the following worker affinities:

| Worker PID | Logical CPUs | Physical core |
|---|---|---|
| 2323760 | 4, 260 | 4 |
| 2323825 | 5, 261 | 5 |
| 2323890 | 6, 262 | 6 |
| 2323907 | 7, 263 | 7 |

Each worker received both logical CPUs (hyperthreads) of one physical core. The four workers were assigned four distinct physical cores, with no physical-core overlap.

## Execution result

The run completed successfully:

- Pool startup: 0.3685 s
- Compute: 0.0409 s
- Total: 0.4205 s
- Scenarios processed: 20
- Stations: 60
- Output: `results/affinity_haskell_test_42880/`

The generated `summary.json` and `scenarios.csv` were retained as raw diagnostic output.

## Conclusion and limitations

The diagnostic confirms that optional multiprocessing worker pinning works on Haskell under a real Slurm allocation. Each worker received a distinct physical core, with both of that core's logical CPUs in its affinity mask.

This validates CPU placement only. It does not establish performance isolation because Haskell is a shared compute node. The small workload and single run must not be used to draw performance conclusions.

The final MPI–multiprocessing comparison must still record node load and verify rank/worker affinity for its actual configurations.

## AI Use and Acknowledgement

ChatGPT (OpenAI) assisted with interpreting the diagnostic output and drafting this validation note. The author reviewed the evidence and documentation.
