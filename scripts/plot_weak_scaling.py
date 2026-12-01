# AI USE AND REFERENCES
#
# The initial implementation of the weak-scaling plot script was
# developed with assistance from Claude (Anthropic, https://claude.ai).
#
# I used Claude to understand how weak scaling differs from strong
# scaling, decide how to plot elapsed time against the worker count with
# a constant ideal line, calculate weak-scaling efficiency from repeated
# runs, and improve and correct the wording of the comments and
# documentation. I also used Claude to help with the structure and
# layout of the documentation and to clean it up.
#
# I also ran the script on the weak-scaling timing CSV from our cluster
# jobs and checked the results against the raw rows.
#
# Prompts included requests to read docs/experiment_matrix_nov30.md,
# docs/timing_schema.md and scripts/plot_scaling.py, plot weak scaling
# with the median and min-max spread, and refuse rows from different
# nodes, seeds, kernels or code versions.
#
# References:
# https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.errorbar.html
# https://docs.python.org/3/library/statistics.html#statistics.median
# https://hpc-wiki.info/hpc/Scaling

"""
Plot weak scaling from a timing CSV.

In weak scaling the work per worker stays the same while the number of
workers grows (here about 3,125 scenarios per worker: 1 worker = 3,125
scenarios, 32 workers = 100,000). If the program scaled perfectly, the
elapsed time would stay constant.

The CSV is the one written by scripts/run_benchmark.py (columns in
docs/timing_schema.md). This script only reads measured rows: it never
invents or fills in missing timings.

For every worker count it takes the median of the repeated runs (and the
minimum and maximum, to show the spread), then calculates:

    weak-scaling efficiency  E_w(p) = T(1) / T(p)

where T(1) is the median time with 1 worker and T(p) with p workers.
1.0 means the time stayed flat; 0.8 means the run took 25% longer.

Rows are only compared if they share the node, dataset, seed, kernel,
implementation and git commit, and the scenarios per worker must be the
same for every worker count. Otherwise the script stops and says why.
If a configuration has fewer than --min-reps repetitions (5 by default),
or a row was not run through Slurm, the plot is marked PRELIMINARY.

Usage (from the repository root):
    python scripts/plot_weak_scaling.py results/timings/weak_scaling_haskell.csv

Outputs (in --out-dir, default results/plots/):
    weak_scaling_<metric>.png       elapsed time and efficiency plot
    weak_scaling_<metric>.csv       the numbers behind the plot
"""

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # write image files without needing a screen
import matplotlib.pyplot as plt

REQUIRED = ["implementation", "dataset", "workers", "scenarios", "seed",
            "repetition", "compute_s", "elapsed_s", "node", "slurm_job_id",
            "git_commit", "node_load_1m"]

PLANNED_WORKERS = [1, 2, 4, 8, 16, 32]


# --------------------------------------------------
# 1. Read the CSV and check the rows can be compared
# --------------------------------------------------

def read_rows(path, implementation):
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        missing = [name for name in REQUIRED if name not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"{path} is missing columns: {', '.join(missing)}")
        rows = [row for row in reader if row["implementation"] == implementation]
    if not rows:
        sys.exit(f"No {implementation} rows in {path}.")
    for row in rows:
        row["workers"] = int(row["workers"])
        row["scenarios"] = int(row["scenarios"])
        row["repetition"] = int(row["repetition"])
        row["elapsed_s"] = float(row["elapsed_s"])
        row["compute_s"] = float(row["compute_s"])
        row["node_load_1m"] = float(row["node_load_1m"]) if row["node_load_1m"] else None
        row["pool_startup_s"] = float(row.get("pool_startup_s") or 0)
        row["kernel"] = row.get("kernel") or "unknown"
    return rows


def check_comparable(rows):
    """Weak-scaling rows must share everything except workers and scenarios."""
    problems = []
    for name in ["node", "dataset", "seed", "kernel", "git_commit"]:
        values = sorted({str(row[name]) for row in rows})
        if len(values) > 1:
            problems.append(f"  {name}: {values}")
    per_worker = sorted({row["scenarios"] / row["workers"] for row in rows})
    if len(per_worker) > 1:
        problems.append(f"  scenarios per worker: {per_worker}")
    if problems:
        sys.exit("These rows cannot be compared as one weak-scaling experiment, "
                 "they differ in:\n" + "\n".join(problems))
    return per_worker[0]


# --------------------------------------------------
# 2. Statistics per worker count
# --------------------------------------------------

def scaling_table(rows, metric):
    by_workers = defaultdict(list)
    for row in rows:
        by_workers[row["workers"]].append(row)
    if 1 not in by_workers:
        sys.exit("No 1-worker rows: cannot calculate T(1).")

    t1 = statistics.median(r[metric] for r in by_workers[1])
    table = []
    for workers in sorted(by_workers):
        group = by_workers[workers]
        times = [r[metric] for r in group]
        median = statistics.median(times)
        loads = [r["node_load_1m"] for r in group if r["node_load_1m"] is not None]
        table.append({
            "workers": workers,
            "scenarios": group[0]["scenarios"],
            "reps": len(times),
            "median_s": median,
            "min_s": min(times),
            "max_s": max(times),
            "spread_pct": (max(times) - min(times)) / median * 100,
            "efficiency": t1 / median,
            "pool_startup_s": statistics.median(r["pool_startup_s"] for r in group),
            "node_load_1m": statistics.median(loads) if loads else float("nan"),
        })
    return t1, table


def find_warnings(rows, table, args):
    warnings = []
    for line in table:
        if line["reps"] < args.min_reps:
            warnings.append(f"{line['workers']} workers: only {line['reps']} "
                            f"repetitions (need {args.min_reps})")
    if any(not row["slurm_job_id"] for row in rows):
        warnings.append("some rows were not run through Slurm (empty slurm_job_id)")
    missing = [p for p in PLANNED_WORKERS if p not in {line["workers"] for line in table}]
    if missing:
        warnings.append(f"no measurements for {missing} workers")
    return warnings


# --------------------------------------------------
# 3. Plot and save
# --------------------------------------------------

def plot(rows, t1, table, per_worker, warnings, args):
    workers = [line["workers"] for line in table]
    medians = [line["median_s"] for line in table]
    below = [line["median_s"] - line["min_s"] for line in table]
    above = [line["max_s"] - line["median_s"] for line in table]
    efficiency = [line["efficiency"] for line in table]
    ticks = sorted(set(workers) | {1})

    figure, (left, right) = plt.subplots(1, 2, figsize=(12, 5))

    left.axhline(t1, linestyle="--", color="grey", label="Ideal (constant time)")
    left.errorbar(workers, medians, yerr=[below, above], marker="o", capsize=4,
                  label="Measured median (min–max of runs)")
    for line in table:
        left.annotate(f"{line['scenarios']:,}", (line["workers"], line["median_s"]),
                      textcoords="offset points", xytext=(0, 10), ha="center",
                      fontsize=8, color="dimgrey")
    left.set_xscale("log", base=2)
    left.set_xticks(ticks, [str(p) for p in ticks])
    left.set_ylim(0, max(line["max_s"] for line in table) * 1.25)
    left.set_xlabel("Workers (p)")
    left.set_ylabel(f"Time per run, {args.metric} (s)")
    left.set_title("Elapsed time (labels: total scenarios)")
    left.grid(True, alpha=0.3)
    left.legend(loc="lower left")

    right.axhline(1.0, linestyle="--", color="grey", label="Ideal (E = 1)")
    right.plot(workers, efficiency, marker="o", label="Measured T(1) / T(p)")
    right.set_xscale("log", base=2)
    right.set_xticks(ticks, [str(p) for p in ticks])
    right.set_ylim(0, 1.1)
    right.set_xlabel("Workers (p)")
    right.set_ylabel("Weak-scaling efficiency")
    right.set_title("Weak-scaling efficiency")
    right.grid(True, alpha=0.3)
    right.legend(loc="lower left")

    first = rows[0]
    title = (f"Weak scaling – {args.implementation}, {per_worker:,.0f} scenarios per worker, "
             f"kernel {first['kernel']}, metric {args.metric}")
    if warnings:
        title = "PRELIMINARY – " + title
    figure.suptitle(title, fontweight="bold", color="firebrick" if warnings else "black")
    jobs = sorted({row["slurm_job_id"] for row in rows})
    footer = (f"T(1) = {t1:.2f} s (median, 1 worker).  Source: {args.csv.name}.  "
              f"Node: {first['node']}.  Commit: {first['git_commit']}.  "
              f"Slurm jobs: {', '.join(jobs)}.")
    figure.text(0.5, 0.01, footer, ha="center", fontsize=8)
    figure.tight_layout(rect=(0, 0.04, 1, 0.95))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    image = args.out_dir / f"weak_scaling_{args.metric}.png"
    figure.savefig(image, dpi=150)
    plt.close(figure)
    return image


def save_table(t1, table, args):
    path = args.out_dir / f"weak_scaling_{args.metric}.csv"
    columns = ["workers", "scenarios", "reps", "median_s", "min_s", "max_s",
               "spread_pct", "efficiency", "pool_startup_s", "node_load_1m"]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["T1_median_s", round(t1, 4)])
        writer.writerow(columns)
        for line in table:
            writer.writerow([line[c] if isinstance(line[c], int) else round(line[c], 4)
                             for c in columns])
    return path


# --------------------------------------------------
# 4. Main
# --------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path, help="timing CSV from scripts/run_benchmark.py")
    parser.add_argument("--metric", choices=["elapsed_s", "compute_s"], default="elapsed_s")
    parser.add_argument("--implementation", default="multiprocessing")
    parser.add_argument("--min-reps", type=int, default=5)
    parser.add_argument("--out-dir", type=Path, default=Path("results/plots"))
    args = parser.parse_args(argv)

    rows = read_rows(args.csv, args.implementation)
    per_worker = check_comparable(rows)
    t1, table = scaling_table(rows, args.metric)
    warnings = find_warnings(rows, table, args)
    image = plot(rows, t1, table, per_worker, warnings, args)
    numbers = save_table(t1, table, args)

    print(f"{per_worker:,.0f} scenarios per worker, T(1) = {t1:.3f} s ({args.metric})\n")
    print(f"{'workers':>7} {'scenarios':>9} {'reps':>4} {'median s':>9} {'min s':>8} "
          f"{'max s':>8} {'spread':>7} {'efficiency':>10} {'startup s':>9} {'load 1m':>8}")
    for line in table:
        print(f"{line['workers']:7d} {line['scenarios']:9d} {line['reps']:4d} "
              f"{line['median_s']:9.3f} {line['min_s']:8.3f} {line['max_s']:8.3f} "
              f"{line['spread_pct']:6.1f}% {line['efficiency']:10.3f} "
              f"{line['pool_startup_s']:9.3f} {line['node_load_1m']:8.1f}")
    for message in warnings:
        print("WARNING:", message)
    if warnings:
        print("\nThe plot is marked PRELIMINARY.")
    print(f"\nSaved {image} and {numbers}")


if __name__ == "__main__":
    main()
