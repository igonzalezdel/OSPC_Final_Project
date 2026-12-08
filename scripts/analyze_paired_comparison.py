# AI USE AND REFERENCES
#
# Developed with assistance from ChatGPT (OpenAI).
# ChatGPT assisted with structuring the paired MPI/multiprocessing
# analysis, validation checks and summary calculations.
# The author reviewed, adapted and tested the script against the
# project's measured Slurm timing CSV files.
#
# References:
# - Python csv: https://docs.python.org/3/library/csv.html
# - Python statistics: https://docs.python.org/3/library/statistics.html
# - Amdahl's law: https://en.wikipedia.org/wiki/Amdahl%27s_law

"""Validate and summarise the final paired MPI/multiprocessing campaign."""

import csv
import json
import statistics
import sys
from pathlib import Path

WORKERS = [1, 2, 4, 8, 16, 32]
OPTIONAL_WORKERS = [64]  # 64 workers on 64 logical CPUs (32 physical cores, SMT)
SCENARIOS = 110000
SEED = 42
REPETITIONS = 5

# Sequential baseline: job 43417 on haskell, commit 9e6ff7e, 110,000 scenarios,
# median of 5 runs (docs/timings/final_sequential_validation.csv).
# Speedups must compare like with like: compute with compute, elapsed with elapsed.
BASELINE_COMPUTE_S = 658.2329
BASELINE_ELAPSED_S = 658.4974
BASELINE = {"compute": BASELINE_COMPUTE_S, "elapsed": BASELINE_ELAPSED_S}

# Raw per-job CSVs. The archived copies in GitHub are the default, so the
# summary can be rebuilt from a fresh clone; pass results/timings to use the
# live cluster files instead.
TIMING_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/timings/paired_raw")
OUTPUT_DIR = Path("docs/timings")


def read_csv(path, required):
    if not path.exists():
        raise ValueError(f"Missing file: {path}")

    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        missing = sorted(set(required) - set(reader.fieldnames or []))
        if missing:
            raise ValueError(f"{path} missing columns: {missing}")
        rows = list(reader)

    if not rows:
        raise ValueError(f"No data rows in {path}")
    return rows


def check_common(rows, workers, implementation, job_id):
    commits = {row["git_commit"] for row in rows}
    if len(commits) != 1:
        raise ValueError(
            f"{implementation}, {workers} workers: several git commits {sorted(commits)}"
        )
    for row in rows:
        expected = {
            "workers": workers,
            "scenarios": SCENARIOS,
            "seed": SEED,
            "repetition": int(row["repetition"]),
            "implementation": implementation,
            "node": "haskell",
            "slurm_job_id": job_id,
        }
        for field, value in expected.items():
            if row[field] != str(value):
                raise ValueError(
                    f"Unexpected {field} in {implementation}, "
                    f"{workers} workers: {row[field]} != {value}"
                )


def check_repetitions(rows, label):
    implementations = sorted({row["implementation"] for row in rows})

    for implementation in implementations:
        implementation_rows = [
            row for row in rows
            if row["implementation"] == implementation
        ]
        reps = sorted(int(row["repetition"]) for row in implementation_rows)

        if reps != list(range(1, REPETITIONS + 1)):
            raise ValueError(
                f"{label} ({implementation}): "
                f"expected repetitions 1 to 5, got {reps}"
            )


def affinity_pairs(row, field):
    entries = json.loads(row[field])
    return sorted(tuple(item["logical_cpus"]) for item in entries)


def median(rows, field):
    return statistics.median(float(row[field]) for row in rows)


def spread(rows, field):
    values = [float(row[field]) for row in rows]
    return min(values), max(values)


def main():
    summary_rows = []
    detail_rows = []

    optional = [
        w for w in OPTIONAL_WORKERS
        if list(TIMING_DIR.glob(f"paired_w{w}_s{SCENARIOS}_job*_comparison.csv"))
    ]
    for workers in WORKERS + optional:
        pattern = f"paired_w{workers}_s{SCENARIOS}_job*_comparison.csv"
        matches = list(TIMING_DIR.glob(pattern))
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one comparison CSV for {workers} workers; "
                f"found {len(matches)}"
            )

        comparison_path = matches[0]
        job_id = comparison_path.stem.split("_job")[-1].split("_")[0]

        prefix = f"paired_w{workers}_s{SCENARIOS}_job{job_id}"
        mp_path = TIMING_DIR / f"{prefix}_multiprocessing.csv"
        mpi_path = TIMING_DIR / f"{prefix}_mpi.csv"

        comparison = read_csv(comparison_path, [
            "implementation", "workers", "scenarios", "seed",
            "repetition", "external_wall_s", "node", "slurm_job_id",
            "git_commit", "return_code",
        ])
        mp_rows = read_csv(mp_path, [
            "implementation", "workers", "scenarios", "seed",
            "repetition", "compute_s", "elapsed_s", "pool_startup_s",
            "node", "slurm_job_id", "git_commit", "worker_affinity",
        ])
        mpi_rows = read_csv(mpi_path, [
            "implementation", "workers", "scenarios", "seed",
            "repetition", "compute_s", "elapsed_s", "comm_s",
            "compute_min_s", "compute_mean_s", "compute_max_s",
            "node", "slurm_job_id", "git_commit", "cpu_affinity",
        ])

        for rows, label in [
            (comparison, "external comparison"),
            (mp_rows, "multiprocessing"),
            (mpi_rows, "MPI"),
        ]:
            check_repetitions(rows, label)

            if label == "external comparison":
                for implementation in ("multiprocessing", "mpi"):
                    implementation_rows = [
                        row for row in rows
                        if row["implementation"] == implementation
                    ]
                    if len(implementation_rows) != REPETITIONS:
                        raise ValueError(
                            f"{workers} workers: expected five external "
                            f"rows for {implementation}"
                        )
                    check_common(
                        implementation_rows, workers, implementation, job_id
                    )
            else:
                implementation = "multiprocessing" if label == "multiprocessing" else "mpi"
                check_common(rows, workers, implementation, job_id)

        if len(comparison) != 10:
            raise ValueError(f"{comparison_path}: expected 10 rows")
        if any(int(row["return_code"]) != 0 for row in comparison):
            raise ValueError(f"{comparison_path}: unsuccessful subprocess")

        def by_rep(rows):
            return {int(row["repetition"]): row for row in rows}

        comparison_by_rep = by_rep(comparison)
        mp_by_rep = by_rep(mp_rows)
        mpi_by_rep = by_rep(mpi_rows)

        if len(mp_by_rep) != 5 or len(mpi_by_rep) != 5:
            raise ValueError(f"{workers} workers: duplicate repetitions")

        for rep in range(1, REPETITIONS + 1):
            mp = mp_by_rep[rep]
            mpi = mpi_by_rep[rep]
            external_mp = comparison_by_rep[rep]
            external_mpi = comparison_by_rep[rep + 5] if False else None

            # Find each implementation's external timing for this repetition.
            external_rows = [
                row for row in comparison
                if int(row["repetition"]) == rep
            ]
            external_by_impl = {
                row["implementation"]: row for row in external_rows
            }
            if set(external_by_impl) != {"multiprocessing", "mpi"}:
                raise ValueError(f"{workers} workers, rep {rep}: bad paired rows")

            if affinity_pairs(mp, "worker_affinity") != affinity_pairs(
                mpi, "cpu_affinity"
            ):
                raise ValueError(
                    f"{workers} workers, rep {rep}: CPU affinity mismatch"
                )

            rank_min = float(mpi["compute_min_s"])
            rank_mean = float(mpi["compute_mean_s"])
            rank_max = float(mpi["compute_max_s"])
            imbalance = 100 * (rank_max - rank_min) / rank_mean

            detail_rows.append({
                "workers": workers,
                "repetition": rep,
                "job_id": job_id,
                "mp_compute_s": mp["compute_s"],
                "mp_elapsed_s": mp["elapsed_s"],
                "mp_pool_startup_s": mp["pool_startup_s"],
                "mpi_compute_s": mpi["compute_s"],
                "mpi_elapsed_s": mpi["elapsed_s"],
                "mpi_comm_s": mpi["comm_s"],
                "mpi_rank_compute_min_s": mpi["compute_min_s"],
                "mpi_rank_compute_mean_s": mpi["compute_mean_s"],
                "mpi_rank_compute_max_s": mpi["compute_max_s"],
                "mpi_rank_imbalance_pct": f"{imbalance:.4f}",
                "mp_external_wall_s": external_by_impl[
                    "multiprocessing"
                ]["external_wall_s"],
                "mpi_external_wall_s": external_by_impl[
                    "mpi"
                ]["external_wall_s"],
                "node_load_before_mp": external_by_impl[
                    "multiprocessing"
                ]["node_load_before"],
                "node_load_before_mpi": external_by_impl[
                    "mpi"
                ]["node_load_before"],
            })

        def add_summary(name, rows, field, prefix_name):
            med = median(rows, field)
            low, high = spread(rows, field)
            summary[f"{prefix_name}_{name}_median_s"] = f"{med:.4f}"
            summary[f"{prefix_name}_{name}_min_s"] = f"{low:.4f}"
            summary[f"{prefix_name}_{name}_max_s"] = f"{high:.4f}"
            baseline = BASELINE[name]
            summary[f"{prefix_name}_{name}_speedup"] = f"{baseline / med:.4f}"
            # Efficiency per physical core: 64 workers run on 32 cores.
            cores = min(workers, 32)
            summary[f"{prefix_name}_{name}_efficiency"] = (
                f"{baseline / med / cores:.4f}"
            )

        mp_external = [
            row for row in detail_rows if row["workers"] == workers
        ]

        summary = {
            "workers": workers,
            "scenarios": SCENARIOS,
            "repetitions": REPETITIONS,
            "job_id": job_id,
            "node": "haskell",
            "git_commit": mp_rows[0]["git_commit"],
            "physical_cores": min(workers, 32),
            "sequential_baseline_compute_s": f"{BASELINE_COMPUTE_S:.4f}",
            "sequential_baseline_elapsed_s": f"{BASELINE_ELAPSED_S:.4f}",
        }

        add_summary("compute", mp_rows, "compute_s", "mp")
        add_summary("elapsed", mp_rows, "elapsed_s", "mp")
        add_summary("compute", mpi_rows, "compute_s", "mpi")
        add_summary("elapsed", mpi_rows, "elapsed_s", "mpi")

        for label, field in [
            ("mp_external", "mp_external_wall_s"),
            ("mpi_external", "mpi_external_wall_s"),
        ]:
            values = [float(row[field]) for row in mp_external]
            med = statistics.median(values)
            summary[f"{label}_median_s"] = f"{med:.4f}"
            summary[f"{label}_min_s"] = f"{min(values):.4f}"
            summary[f"{label}_max_s"] = f"{max(values):.4f}"

        summary["mp_pool_startup_median_s"] = f"{median(mp_rows, 'pool_startup_s'):.4f}"
        summary["mpi_comm_median_s"] = f"{median(mpi_rows, 'comm_s'):.4f}"
        summary["mpi_rank_imbalance_median_pct"] = f"{statistics.median(float(row['mpi_rank_imbalance_pct']) for row in mp_external):.4f}"

        summary_rows.append(summary)
        print(f"Validated {workers} workers/ranks, job {job_id}: 5 paired repetitions")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    def write_table(path, rows):
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    write_table(OUTPUT_DIR / "paired_campaign_summary.csv", summary_rows)
    write_table(OUTPUT_DIR / "paired_campaign_repetitions.csv", detail_rows)

    n = len(summary_rows)
    print(f"\nCampaign validation successful: {n} configurations, "
          f"{n * REPETITIONS} paired repetitions.")
    print(f"Summary: {OUTPUT_DIR / 'paired_campaign_summary.csv'}")
    print(f"Repetitions: {OUTPUT_DIR / 'paired_campaign_repetitions.csv'}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as error:
        sys.exit(f"ERROR: {error}")
