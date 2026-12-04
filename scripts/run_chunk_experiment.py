# AI USE AND REFERENCES
#
# This script was developed with assistance from Claude (Anthropic).
# AI assistance was used to design the per-worker instrumentation, the
# summary measures (busy time, tail, shared cores) and the run order.
# It was reviewed and tested by the author against the existing driver
# and tests (tests/test_parallel.py).
#
# Prompts included requests to test the professor's explanations for the
# efficiency drop from 8 workers (chunk-level tail imbalance and unpinned
# pool workers) with repeatable measurements, without changing results.

"""Experiment E: pool chunk size, worker utilization and CPU affinity.

For one worker count, runs every combination of
    chunks per worker in --chunks (default 1 4 16 64)
    pinned / unpinned workers
--reps times, inside the same Slurm allocation, and writes:

    <out>/runs.csv     one row per run (timings + utilization summary)
    <out>/chunks.csv   one row per chunk (worker, scenarios, start/end, CPU)

Run order: for each repetition, every configuration once, so slow drifts in
node load affect all configurations alike.

Usage (from the repository root, inside a Slurm job):
    python scripts/run_chunk_experiment.py --workers 8 --scenarios 100000 \
        --reps 5 --out results/chunk_experiment
"""

import argparse
import csv
import fcntl
import os
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.parallel import cpus_and_cores, run_parallel  # noqa: E402
from src.railway_data import load_railway_data  # noqa: E402

PARAMS = {"min_disruptions": 1, "max_disruptions": 3, "block_probability": 0.5,
          "min_delay": 5, "max_delay": 30}

RUN_COLUMNS = [
    "timestamp_utc", "git_commit", "node", "slurm_job_id", "node_load_1m",
    "cpus", "physical_cores", "kernel", "workers", "scenarios", "seed", "repetition",
    "chunks_per_worker", "n_chunks", "pinned",
    "pool_startup_s", "compute_s", "elapsed_s",
    "busy_mean_s", "busy_min_s", "busy_max_s", "imbalance_max_over_mean",
    "utilization", "tail_s", "first_start_lag_s", "collect_after_last_chunk_s",
    "workers_used", "cores_shared_by_2plus_workers", "workers_that_moved_cpu",
    "check_lost_trips", "check_extra_delay_min",
]
CHUNK_COLUMNS = [
    "slurm_job_id", "workers", "chunks_per_worker", "pinned", "repetition",
    "pid", "worker_index", "chunk_start", "n_scenarios",
    "start_s", "end_s", "duration_s", "cpu_start", "cpu_end", "affinity_size",
]


def git_commit():
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                                capture_output=True, text=True, check=True).stdout.strip()
        changed = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                                 cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return commit + ("-modified" if changed else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def node_load_1m():
    try:
        return float(Path("/proc/loadavg").read_text().split()[0])
    except OSError:
        return ""


def core_of(cpu):
    """(package, core) of a logical CPU, or the CPU itself if unknown."""
    topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
    try:
        return ((topology / "physical_package_id").read_text().strip(),
                (topology / "core_id").read_text().strip())
    except OSError:
        return ("?", str(cpu))


def summarize(timing, workers):
    """Per-run utilization measures from the per-chunk records."""
    stats = timing["chunk_stats"]
    t0 = timing["compute_start_mono"]
    compute_s = timing["compute"]

    by_worker = defaultdict(list)
    for s in stats:
        by_worker[s["pid"]].append(s)

    busy, last_end, first_start, moved, main_core = [], [], [], 0, []
    for chunks in by_worker.values():
        busy.append(sum(c["t_end"] - c["t_start"] for c in chunks))
        last_end.append(max(c["t_end"] for c in chunks))
        first_start.append(min(c["t_start"] for c in chunks))
        cpus = [c["cpu_start"] for c in chunks] + [c["cpu_end"] for c in chunks]
        if len(set(cpus)) > 1:
            moved += 1
        # the core this worker ran on most often
        main_core.append(Counter(core_of(c) for c in cpus).most_common(1)[0][0])

    mean_busy = sum(busy) / len(busy)
    shared = sum(1 for n in Counter(main_core).values() if n > 1)
    return {
        "busy_mean_s": mean_busy,
        "busy_min_s": min(busy),
        "busy_max_s": max(busy),
        "imbalance_max_over_mean": max(busy) / mean_busy if mean_busy else "",
        # share of the reserved worker time spent computing scenarios
        "utilization": sum(busy) / (workers * compute_s) if compute_s else "",
        # how long the earliest-finishing worker waited for the last one
        "tail_s": max(last_end) - min(last_end),
        "first_start_lag_s": min(first_start) - t0,
        "collect_after_last_chunk_s": timing["compute_end_mono"] - max(last_end),
        "workers_used": len(by_worker),
        "cores_shared_by_2plus_workers": shared,
        "workers_that_moved_cpu": moved,
    }


def append_rows(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+", newline="", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        try:
            file.seek(0)
            header = next(csv.reader(file), [])
            if header and header != columns:
                raise SystemExit(f"{path} has different columns; use a new --out folder")
            file.seek(0, os.SEEK_END)
            writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
            if not header:
                writer.writeheader()
            writer.writerows(rows)
        finally:
            fcntl.flock(file, fcntl.LOCK_UN)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--scenarios", type=int, required=True)
    parser.add_argument("--reps", type=int, default=5)
    parser.add_argument("--chunks", type=int, nargs="+", default=[1, 4, 16, 64])
    parser.add_argument("--pin-modes", nargs="+", default=["off", "on"], choices=["off", "on"])
    parser.add_argument("--kernel", choices=["python", "numpy"], default="python")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--data", default="data/madrid_cercanias")
    parser.add_argument("--out", type=Path, default=Path("results/chunk_experiment"))
    args = parser.parse_args(argv)

    data = load_railway_data(args.data)
    network, demand = data["network"], data["demand"]
    cpus, cores = cpus_and_cores()
    commit, node = git_commit(), platform.node()
    job = os.environ.get("SLURM_JOB_ID", "")

    print(f"node {node} job {job}: {cpus} CPUs = {cores} physical cores, "
          f"{args.workers} workers, {args.scenarios} scenarios, commit {commit}")
    if cores is not None and args.workers > cores:
        print(f"WARNING: {args.workers} workers but {cores} physical cores")

    for rep in range(1, args.reps + 1):
        for chunks_per_worker in args.chunks:
            for pin_mode in args.pin_modes:
                pin = pin_mode == "on"
                load = node_load_1m()
                stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                rows, timing = run_parallel(network, demand, args.scenarios, args.workers,
                                            args.seed, PARAMS, args.kernel,
                                            chunks_per_worker, pin=pin, instrument=True)
                summary = summarize(timing, args.workers)
                run = {
                    "timestamp_utc": stamp, "git_commit": commit, "node": node,
                    "slurm_job_id": job, "node_load_1m": load,
                    "cpus": cpus, "physical_cores": cores if cores is not None else "",
                    "kernel": args.kernel, "workers": args.workers,
                    "scenarios": args.scenarios, "seed": args.seed, "repetition": rep,
                    "chunks_per_worker": chunks_per_worker, "n_chunks": timing["n_chunks"],
                    "pinned": int(timing["pinned"]),
                    "pool_startup_s": timing["pool_startup"],
                    "compute_s": timing["compute"],
                    "elapsed_s": timing["pool_startup"] + timing["compute"],
                    **summary,
                    # identical in every run if the results do not depend on the configuration
                    "check_lost_trips": sum(r["lost_trips"] for r in rows),
                    "check_extra_delay_min": sum(r["extra_delay_min"] for r in rows),
                }
                for key, value in run.items():
                    if isinstance(value, float):
                        run[key] = round(value, 6)
                t0 = timing["compute_start_mono"]
                chunk_rows = [{
                    "slurm_job_id": job, "workers": args.workers,
                    "chunks_per_worker": chunks_per_worker, "pinned": int(timing["pinned"]),
                    "repetition": rep, "pid": s["pid"], "worker_index": s["worker_index"],
                    "chunk_start": s["chunk_start"], "n_scenarios": s["n_scenarios"],
                    "start_s": round(s["t_start"] - t0, 6), "end_s": round(s["t_end"] - t0, 6),
                    "duration_s": round(s["t_end"] - s["t_start"], 6),
                    "cpu_start": s["cpu_start"], "cpu_end": s["cpu_end"],
                    "affinity_size": s["affinity_size"],
                } for s in timing["chunk_stats"]]
                append_rows(args.out / "runs.csv", RUN_COLUMNS, [run])
                append_rows(args.out / "chunks.csv", CHUNK_COLUMNS, chunk_rows)
                print(f"rep {rep} | chunks/worker {chunks_per_worker:>3} | pin {pin_mode:>3} | "
                      f"compute {run['compute_s']:.2f} s | util {run['utilization']:.3f} | "
                      f"tail {run['tail_s']:.2f} s | shared cores "
                      f"{run['cores_shared_by_2plus_workers']} | load {load}", flush=True)


if __name__ == "__main__":
    main()
