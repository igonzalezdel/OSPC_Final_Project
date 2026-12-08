#!/usr/bin/env python3
"""
Run matched MPI and multiprocessing benchmarks within one Slurm allocation.

AI USE AND REFERENCES
Developed with assistance from ChatGPT (OpenAI). The author reviewed,
adapted, and tested the implementation.
"""

import argparse
import csv
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def parse_args():
    parser = argparse.ArgumentParser(
        description="Paired MPI and multiprocessing railway benchmark."
    )
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--scenarios", type=int, default=110000)
    parser.add_argument("--reps", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--data", default="data/madrid_cercanias")
    parser.add_argument("--kernel", choices=["python"], default="python")
    parser.add_argument("--output-dir", default="results/timings")
    return parser.parse_args()


def node_load():
    try:
        return float(Path("/proc/loadavg").read_text().split()[0])
    except OSError:
        return ""


def run_command(command, label, repetition, paired_rows, args, git_commit, allocated_cpus):
    """Run one benchmark command and measure its complete wall time."""
    start_utc = datetime.now(timezone.utc).isoformat()
    load_before = node_load()
    start = time.perf_counter()

    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
    )

    wall_s = time.perf_counter() - start
    load_after = node_load()

    print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")

    if result.returncode != 0:
        raise RuntimeError(
            f"{label} repetition {repetition} failed "
            f"with exit code {result.returncode}"
        )

    paired_rows.append({
        "timestamp_utc": start_utc,
        "implementation": label,
        "git_commit": git_commit,
        "dataset": args.data,
        "kernel": args.kernel,
        "allocated_cpus": allocated_cpus,
        "workers": args.workers,
        "scenarios": args.scenarios,
        "seed": args.seed,
        "repetition": repetition,
        "external_wall_s": round(wall_s, 4),
        "node": platform.node(),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID", ""),
        "node_load_before": load_before,
        "node_load_after": load_after,
        "return_code": result.returncode,
    })

    print(
        f"PAIRED | {label} | repetition {repetition} | "
        f"external wall time {wall_s:.2f} s"
    )


def append_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0

    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        if write_header:
            writer.writeheader()
        writer.writerows(rows)


def main():
    args = parse_args()

    if args.workers not in (1, 2, 4, 8, 16, 32, 64):
        raise SystemExit("workers must be one of 1, 2, 4, 8, 16, 32, 64")
    if args.scenarios < 1 or args.reps < 1:
        raise SystemExit("scenarios and repetitions must be positive")

    # 1-32 workers: one physical core (2 logical CPUs) per worker.
    # 64 workers: one logical CPU per worker, i.e. 64 logical CPUs on 32
    # physical cores (two workers share each core through SMT). This keeps the
    # job inside the 64-CPU per-user limit instead of asking for 128 CPUs.
    cpus_per_worker = 1 if args.workers == 64 else 2
    expected_cpus = cpus_per_worker * args.workers
    allocated_cpus = int(os.environ.get("SLURM_CPUS_PER_TASK", "0"))
    allocated_tasks = int(os.environ.get("SLURM_NTASKS", "0"))

    if allocated_cpus != expected_cpus:
        raise SystemExit(
            f"Expected {expected_cpus} allocated CPUs, got {allocated_cpus}"
        )
    if allocated_tasks != 1:
        raise SystemExit(
            f"The comparison job must allocate one orchestrator task, got {allocated_tasks}"
        )

    output_dir = ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    job_id = os.environ.get("SLURM_JOB_ID", "local")
    prefix = f"paired_w{args.workers}_s{args.scenarios}_job{job_id}"

    mp_csv = output_dir / f"{prefix}_multiprocessing.csv"
    mpi_csv = output_dir / f"{prefix}_mpi.csv"
    paired_csv = output_dir / f"{prefix}_comparison.csv"

    print(f"Node: {platform.node()}")
    print(f"Workers/ranks: {args.workers}")
    print(f"Allocated CPUs: {allocated_cpus}")
    print(f"Scenarios: {args.scenarios}; seed: {args.seed}")
    print(f"Repetitions: {args.reps}; kernel: {args.kernel}")
    print(f"Initial node load: {node_load()}")
    git_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()[:7]
    print(f"Git commit: {git_commit}")

    paired_rows = []

    for repetition in range(1, args.reps + 1):
        print(f"\n========== REPETITION {repetition}/{args.reps} ==========")

        multiprocessing_command = [
            sys.executable, "scripts/run_benchmark.py",
            "--implementation", "multiprocessing",
            "--workers", str(args.workers),
            "--scenarios", str(args.scenarios),
            "--repetition", str(repetition),
            "--seed", str(args.seed),
            "--data", args.data,
            "--kernel", args.kernel,
            *(["--pin", "--allow-hyperthreads"] if cpus_per_worker == 1
              else ["--pin-workers"]),
            "--csv", str(mp_csv),
        ]

        mpi_command = [
            "srun",
            "--exact",
            "--overlap",
            "--ntasks", str(args.workers),
            "--cpus-per-task", str(cpus_per_worker),
            "--cpu-bind=" + ("threads" if cpus_per_worker == 1 else "cores"),
            sys.executable, "-m", "src.mpi_simulation",
            "--data", args.data,
            "--scenarios", str(args.scenarios),
            "--seed", str(args.seed),
            "--kernel", args.kernel,
            "--repetition", str(repetition),
            "--timing-csv", str(mpi_csv),
            "--out", str(
                ROOT / "results" / "paired_runs" /
                f"w{args.workers}_job{job_id}_rep{repetition}_mpi"
            ),
        ]

        if repetition % 2 == 1:
            commands = [
                ("multiprocessing", multiprocessing_command),
                ("mpi", mpi_command),
            ]
        else:
            commands = [
                ("mpi", mpi_command),
                ("multiprocessing", multiprocessing_command),
            ]

        for label, command in commands:
            run_command(
                command, label, repetition, paired_rows,
                args, git_commit, allocated_cpus
            )
            append_csv(paired_csv, [paired_rows[-1]])
        print(f"Completed paired repetition {repetition}")

    print("\nPaired comparison completed successfully.")
    print(f"Multiprocessing timings: {mp_csv}")
    print(f"MPI timings:             {mpi_csv}")
    print(f"External paired timings: {paired_csv}")


if __name__ == "__main__":
    main()
