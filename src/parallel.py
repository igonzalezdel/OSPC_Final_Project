# AI USE AND REFERENCES
#
# This module was developed with assistance from Claude (Anthropic).
# AI assistance was used to design the process pool, the chunking of
# scenario numbers, the per-scenario seeding and the timing. It reuses
# the metric code of the sequential simulation (src/simulation.py) and the
# scenario rules of src/scenarios.py, and it was tested against the
# sequential version (tests/test_parallel.py).
#
# Prompts included requests to parallelise independent Monte Carlo
# scenarios with multiprocessing, keep results identical to the sequential
# run, and avoid nested NumPy threads inside worker processes.
#
# References:
# https://docs.python.org/3/library/multiprocessing.html
# https://numpy.org/doc/stable/reference/random/parallel.html (SeedSequence.spawn)

"""Parallel Monte Carlo simulation with a pool of worker processes.

Same scenarios, same Floyd-Warshall and same metrics as src/simulation.py,
but the scenario numbers 0..N-1 are split into chunks and the chunks are
shared between `--workers` processes.

Each worker builds its own scenarios from (seed, scenario number), so:
  - the main process never holds all N scenarios in memory
    (the sequential run needs ~5.5 GB at 100,000 scenarios);
  - scenario generation also runs in parallel;
  - the results are identical for 1, 2, 4, ... 32 workers.

Usage (from the repository root):

    python -m src.parallel --workers 8 --scenarios 100000 --out results/parallel_w8

`scenarios.csv` has the same columns and values as the sequential run, so the
two files can be compared directly.
"""

import os

# One thread per worker process. These must be set before NumPy is imported,
# otherwise each worker could start its own BLAS threads and they would compete
# for the same cores (nested parallelism).
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import argparse
import csv
import json
import multiprocessing as mp
import platform
import time
from datetime import date
from pathlib import Path

import numpy as np

from src.railway_data import load_railway_data
from src.simulation import METRICS, UNITS, aggregate, scenario_metrics, shortest_times
from src.numpy_version import floyd_warshall_numpy


# --------------------------------------------------
# 1. One scenario from (seed, scenario number)
# --------------------------------------------------

def available_links(network):
    # Same list and order as generate_disruption_scenarios (upper triangle)
    return np.argwhere(np.triu(np.isfinite(network), k=1))


def build_scenario(network, links, seed, number, params):
    """Rebuild scenario `number` exactly as src/scenarios.py does.

    SeedSequence(seed).spawn(N)[number] is the same as
    SeedSequence(seed, spawn_key=(number,)), so a worker can create
    scenario `number` without creating the ones before it.
    """
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(number,)))
    scenario = network.copy()

    n_disruptions = rng.integers(params["min_disruptions"], params["max_disruptions"] + 1)
    chosen = rng.choice(len(links), size=n_disruptions, replace=False)

    n_blocked = 0
    for index in chosen:
        i, j = links[index]
        if rng.random() < params["block_probability"]:
            scenario[i, j] = scenario[j, i] = np.inf
            n_blocked += 1
        else:
            delay = int(rng.integers(params["min_delay"], params["max_delay"] + 1))
            scenario[i, j] += delay
            scenario[j, i] += delay

    return scenario, int(n_disruptions), n_blocked


# --------------------------------------------------
# 2. Worker side
# --------------------------------------------------

# Read-only data, set once per worker by init_worker (not sent with every task)
_shared = {}


def physical_core_masks():
    """Return allowed logical CPUs grouped by physical core."""
    if not hasattr(os, "sched_getaffinity"):
        raise RuntimeError("CPU affinity is not supported on this system.")

    masks = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        try:
            package = (topology / "physical_package_id").read_text().strip()
            core = (topology / "core_id").read_text().strip()
        except OSError as error:
            raise RuntimeError(
                f"Cannot read CPU topology for logical CPU {cpu}."
            ) from error

        masks.setdefault((package, core), []).append(cpu)

    return list(masks.values())


def init_worker(network, demand, baseline, links, seed, params, kernel,
                startup_barrier, cpu_masks=None, pin_cpus=None, counter=None):
    # Paired comparisons use both logical CPUs belonging to one physical core.
    if cpu_masks is not None:
        cpu_mask = cpu_masks.get(timeout=120)
        os.sched_setaffinity(0, set(cpu_mask))

    # Preserve the original one-logical-CPU pinning option.
    index = None
    if counter is not None:
        with counter.get_lock():
            index = counter.value
            counter.value += 1

    if pin_cpus and index is not None and hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {pin_cpus[index % len(pin_cpus)]})

    _shared.update(
        network=network, demand=demand, baseline=baseline,
        links=links, seed=seed, params=params, kernel=kernel,
        worker_index=index, startup_barrier=startup_barrier
    )


def current_cpu():
    """The logical CPU this process is running on right now (Linux), or -1."""
    try:
        stat = Path("/proc/self/stat").read_text()
        return int(stat.rsplit(")", 1)[1].split()[36])  # field 39 of /proc/<pid>/stat
    except (OSError, IndexError, ValueError):
        return -1


def solve(matrix, kernel):
    if kernel == "numpy":
        return floyd_warshall_numpy(matrix)
    return shortest_times(matrix)  # pure Python Floyd-Warshall, same as the baseline


def run_chunk(bounds):
    """Run scenarios start..stop-1 and return one result row per scenario."""
    return _run_chunk_rows(bounds)


def run_chunk_timed(bounds):
    """Same as run_chunk, plus when and where the chunk ran.

    time.monotonic() uses the system-wide monotonic clock on Linux, so start
    and end times from different worker processes can be compared with each
    other and with the main process. The extra work per chunk is two clock
    reads and two small file reads, so it does not change the timings.
    """
    cpu_start = current_cpu()
    t_start = time.monotonic()
    rows = _run_chunk_rows(bounds)
    t_end = time.monotonic()
    affinity = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    stat = {
        "pid": os.getpid(),
        "worker_index": _shared.get("worker_index"),
        "chunk_start": bounds[0],
        "n_scenarios": bounds[1] - bounds[0],
        "t_start": t_start,
        "t_end": t_end,
        "cpu_start": cpu_start,
        "cpu_end": current_cpu(),
        "affinity_size": len(affinity),
        "affinity": affinity[0] if len(affinity) == 1 else "",
    }
    return rows, stat


def _run_chunk_rows(bounds):
    start, stop = bounds
    s = _shared
    rows = []
    for number in range(start, stop):
        scenario, n_disruptions, n_blocked = build_scenario(
            s["network"], s["links"], s["seed"], number, s["params"])
        disrupted = solve(scenario, s["kernel"])
        metrics = scenario_metrics(s["baseline"], disrupted, s["demand"])
        rows.append({"scenario": number, "n_disruptions": n_disruptions,
                     "n_blocked": n_blocked, **metrics})
    return rows


# --------------------------------------------------
# 3. Main process: split the work and collect results
# --------------------------------------------------

def make_chunks(n_scenarios, workers, chunks_per_worker):
    """Split 0..N-1 into about workers * chunks_per_worker contiguous ranges.

    Several chunks per worker balance the load (some scenarios are slower),
    while keeping the number of messages between processes small.
    """
    n_chunks = max(1, min(n_scenarios, workers * chunks_per_worker))
    edges = np.linspace(0, n_scenarios, n_chunks + 1).astype(int)
    return [(int(a), int(b)) for a, b in zip(edges[:-1], edges[1:]) if b > a]


def pin_targets(workers):
    """CPUs to pin workers to: one logical CPU per physical core when there are
    enough cores, otherwise every logical CPU (for example 64 workers on 64
    hyperthreads). Only CPUs this process is allowed to use are chosen."""
    if not hasattr(os, "sched_getaffinity"):
        return None
    cpus = sorted(os.sched_getaffinity(0))
    first_per_core = {}
    for cpu in cpus:
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        try:
            key = ((topology / "physical_package_id").read_text().strip(),
                   (topology / "core_id").read_text().strip())
        except OSError:
            return cpus
        first_per_core.setdefault(key, cpu)
    one_per_core = sorted(first_per_core.values())
    return one_per_core if workers <= len(one_per_core) else cpus


def run_parallel(network, demand, n_scenarios, workers, seed, params,
                 kernel="python", chunks_per_worker=4, pin=False,
                 instrument=False, pin_workers=False):
    """Return sorted scenario rows and timing/worker-affinity information.

    pin: legacy option, one logical CPU per worker.
    pin_workers: both logical CPUs of one physical core per worker.
    instrument: include per-chunk timing records.
    """
    baseline = solve(network, kernel)
    links = available_links(network)
    if params["max_disruptions"] > len(links):
        raise ValueError("There are not enough available links.")
    chunks = make_chunks(n_scenarios, workers, chunks_per_worker)

    context = mp.get_context("spawn")
    startup_barrier = context.Barrier(workers)
    counter = context.Value("i", 0)

    cpu_masks = None
    cpu_mask_queue = None
    pin_cpus = pin_targets(workers) if pin and not pin_workers else None

    if pin_workers:
        cpu_masks = physical_core_masks()
        if len(cpu_masks) < workers:
            raise RuntimeError(
                f"Cannot pin {workers} workers: only {len(cpu_masks)} "
                "physical cores are available."
            )

        selected_masks = cpu_masks[:workers]
        if any(len(mask) != 2 for mask in selected_masks):
            raise RuntimeError(
                "Cannot pin workers: each selected physical core must expose "
                "exactly 2 logical CPUs."
            )

        cpu_mask_queue = context.Queue()
        for mask in selected_masks:
            cpu_mask_queue.put(mask)

    t0 = time.perf_counter()
    pool = context.Pool(
        processes=workers,
        initializer=init_worker,
        initargs=(
            network, demand, baseline, links, seed, params, kernel,
            startup_barrier, cpu_mask_queue, pin_cpus, counter
        ),
    )

    # Every worker applies its affinity before the barrier releases.
    worker_affinity = pool.map(_ping, range(workers), chunksize=1)
    startup_s = time.perf_counter() - t0

    task = run_chunk_timed if instrument else run_chunk
    stats = []
    t0 = time.perf_counter()
    compute_start_mono = time.monotonic()
    rows = []

    with pool:
        for result in pool.imap_unordered(task, chunks):
            if instrument:
                chunk_rows, stat = result
                stats.append(stat)
            else:
                chunk_rows = result
            rows.extend(chunk_rows)

    compute_end_mono = time.monotonic()
    compute_s = time.perf_counter() - t0

    if cpu_mask_queue is not None:
        cpu_mask_queue.close()
        cpu_mask_queue.join_thread()

    rows.sort(key=lambda r: r["scenario"])
    timing = {
        "pool_startup": startup_s,
        "compute": compute_s,
        "n_chunks": len(chunks),
        "pinned": bool(pin_cpus is not None or cpu_mask_queue is not None),
        "chunks_per_worker": chunks_per_worker,
        "worker_affinity": sorted(worker_affinity, key=lambda item: item["pid"]),
    }

    if instrument:
        timing.update(
            chunk_stats=stats,
            compute_start_mono=compute_start_mono,
            compute_end_mono=compute_end_mono,
        )

    return rows, timing


def _ping(_):
    _shared["startup_barrier"].wait(timeout=120)
    return {
        "pid": os.getpid(),
        "logical_cpus": sorted(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity") else [],
    }


def cpus_and_cores():
    """Logical CPUs this process may use, and how many physical cores they are.

    On the cluster Slurm gives whole cores, and each core shows up as 2 CPUs
    (hyperthreads). Two workers on the same core compete for it, so the
    scaling runs need one physical core per worker.
    """
    if not hasattr(os, "sched_getaffinity"):
        return os.cpu_count(), None
    cpus = sorted(os.sched_getaffinity(0))
    cores = set()
    for cpu in cpus:
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        try:
            package = (topology / "physical_package_id").read_text().strip()
            core = (topology / "core_id").read_text().strip()
        except OSError:
            return len(cpus), None
        cores.add((package, core))
    return len(cpus), len(cores)


# --------------------------------------------------
# 4. Output files
# --------------------------------------------------

def write_scenario_csv(path, rows):
    # Same columns as src/simulation.py so the two files can be diffed
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["scenario", "n_disruptions", "n_blocked"] + METRICS)
        for r in rows:
            writer.writerow([r["scenario"], r["n_disruptions"], r["n_blocked"]]
                            + [r[name] for name in METRICS])


def append_timing_row(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(row), lineterminator="\n")
        if new_file:
            writer.writeheader()
        writer.writerow(row)


# --------------------------------------------------
# 5. Command line
# --------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Parallel (multiprocessing) Monte Carlo railway disruption simulation.")
    parser.add_argument("--workers", type=int, default=1,
                        help="number of worker processes (1, 2, 4, 8, 16, 32)")
    parser.add_argument("--data", default="data/madrid_cercanias")
    parser.add_argument("--scenarios", type=int, default=20, help="problem size")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-disruptions", type=int, default=1)
    parser.add_argument("--max-disruptions", type=int, default=3)
    parser.add_argument("--block-probability", type=float, default=0.5)
    parser.add_argument("--min-delay", type=int, default=5)
    parser.add_argument("--max-delay", type=int, default=30)
    parser.add_argument("--kernel", choices=["python", "numpy"], default="python",
                        help="Floyd-Warshall used inside each worker (python = same as baseline)")
    parser.add_argument("--chunks-per-worker", type=int, default=4)
    parser.add_argument("--pin", action="store_true",
                        help="pin each worker to one logical CPU (Linux)")
    parser.add_argument("--pin-workers", action="store_true",
                        help="pin each worker to both logical CPUs of one physical core")
    parser.add_argument("--out", default=None,
                        help="output folder (default results/parallel_w<workers>_<scenarios>)")
    parser.add_argument("--timing-csv", default=None,
                        help="append one timing row to this CSV (for scaling runs)")
    parser.add_argument("--repetition", type=int, default=0,
                        help="repetition number, only written to the timing CSV")
    args = parser.parse_args(argv)

    if args.workers < 1:
        parser.error("--workers must be at least 1")
    if args.scenarios < 1:
        parser.error("--scenarios must be at least 1")

    wall_start = time.perf_counter()

    t0 = time.perf_counter()
    data = load_railway_data(args.data)
    network, demand = data["network"], data["demand"]
    input_s = time.perf_counter() - t0

    params = {
        "min_disruptions": args.min_disruptions,
        "max_disruptions": args.max_disruptions,
        "block_probability": args.block_probability,
        "min_delay": args.min_delay,
        "max_delay": args.max_delay,
    }
    rows, timing = run_parallel(network, demand, args.scenarios, args.workers,
                                args.seed, params, args.kernel, args.chunks_per_worker,
                                pin=args.pin, pin_workers=args.pin_workers)

    n_cpus, n_cores = cpus_and_cores()

    out_dir = Path(args.out or f"results/parallel_w{args.workers}_{args.scenarios}")
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    write_scenario_csv(out_dir / "scenarios.csv", rows)
    output_s = time.perf_counter() - t0
    total_s = time.perf_counter() - wall_start

    summary = {
        "version": "multiprocessing",
        "kernel": args.kernel,
        "workers": args.workers,
        "chunks": timing["n_chunks"],
        "chunks_per_worker": args.chunks_per_worker,
        "pinned": timing["pinned"],
        "worker_affinity": timing["worker_affinity"],
        "seed": args.seed,
        "n_scenarios": args.scenarios,
        "n_stations": int(network.shape[0]),
        "scenario_parameters": {
            "min_disruptions": args.min_disruptions,
            "max_disruptions": args.max_disruptions,
            "block_probability": args.block_probability,
            "min_delay_min": args.min_delay,
            "max_delay_min": args.max_delay,
        },
        "dataset": data["metadata"].get("dataset_name", args.data),
        "units": UNITS,
        "aggregate": aggregate(rows),
        "timing_s": {
            "input": input_s,
            "pool_startup": timing["pool_startup"],
            "compute": timing["compute"],
            "output": output_s,
            "total": total_s,
        },
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "node": platform.node(),
        "cpus_available": n_cpus,
        "physical_cores_available": n_cores,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "date": date.today().isoformat(),
    }
    with open(out_dir / "summary.json", "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2)

    if args.timing_csv:
        append_timing_row(args.timing_csv, {
            "version": "multiprocessing",
            "kernel": args.kernel,
            "workers": args.workers,
            "scenarios": args.scenarios,
            "repetition": args.repetition,
            "input_s": round(input_s, 4),
            "pool_startup_s": round(timing["pool_startup"], 4),
            "compute_s": round(timing["compute"], 4),
            "output_s": round(output_s, 4),
            "total_s": round(total_s, 4),
            "cpus": n_cpus,
            "physical_cores": n_cores if n_cores is not None else "",
            "slurm_job_id": summary["slurm_job_id"] or "",
            "node": summary["node"],
            "date": summary["date"],
        })

    available = n_cores if n_cores is not None else n_cpus
    if available and args.workers > available:
        print(f"WARNING: {args.workers} workers but only {available} physical cores "
              f"({n_cpus} CPUs). Timings will not show real speedup.")
    print(f"{args.scenarios} scenarios, {args.workers} workers ({args.kernel}): "
          f"startup {timing['pool_startup']:.2f} s, compute {timing['compute']:.2f} s, "
          f"total {total_s:.2f} s -> {out_dir}/")
    return summary


if __name__ == "__main__":
    main()
