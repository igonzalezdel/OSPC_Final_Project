# AI USE AND REFERENCES
#
# Developed with assistance from ChatGPT (OpenAI).
# ChatGPT assisted with plotting the validated paired MPI and
# multiprocessing benchmark results. The author reviewed and tested
# the script against the consolidated campaign CSV.
#
# References:
# https://matplotlib.org/stable/

"""Plot speedup, efficiency and external wall time for the paired campaign."""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

INPUT = Path("docs/timings/paired_campaign_summary.csv")
OUTPUT = Path("docs/plots")
BASE_WORKERS = [1, 2, 4, 8, 16, 32]  # one physical core per worker
WORKERS = BASE_WORKERS  # becomes [..., 64] when the 64-worker row is present


def read_summary():
    global WORKERS
    with INPUT.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    rows.sort(key=lambda row: int(row["workers"]))

    found = [int(row["workers"]) for row in rows]
    if found not in (BASE_WORKERS, BASE_WORKERS + [64]):
        raise ValueError(f"Expected workers 1-32 (optionally 64), got {found}")
    WORKERS = found

    return rows


def values(rows, field):
    return [float(row[field]) for row in rows]


def main():
    rows = read_summary()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    # Compute speedup
    mp_speedup = values(rows, "mp_compute_speedup")
    mpi_speedup = values(rows, "mpi_compute_speedup")

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(WORKERS, mp_speedup, marker="o", label="Multiprocessing")
    ax.plot(WORKERS, mpi_speedup, marker="s", label="MPI")
    # Ideal speedup is limited by the 32 physical cores; 64 workers use SMT.
    ax.plot(WORKERS, [min(w, 32) for w in WORKERS], linestyle="--",
            label="Ideal (one worker per physical core)")
    if 64 in WORKERS:
        ax.axvline(32, color="grey", linewidth=0.8, alpha=0.6)
        ax.annotate("64 workers share\n32 physical cores (SMT)", (64, mp_speedup[-1]),
                    textcoords="data", xytext=(12, 8), fontsize=8,
                    arrowprops={"arrowstyle": "->", "color": "grey"})
    ax.set_xscale("log", base=2)
    ax.set_xticks(WORKERS, labels=[str(w) for w in WORKERS])
    ax.set_xlabel("Workers / MPI ranks")
    ax.set_ylabel("Speedup")
    ax.set_title("Paired strong scaling: compute speedup")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT / "paired_compute_speedup.png", dpi=200)
    plt.close(fig)

    # Parallel efficiency
    mp_efficiency = values(rows, "mp_compute_efficiency")
    mpi_efficiency = values(rows, "mpi_compute_efficiency")

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(WORKERS, mp_efficiency, marker="o", label="Multiprocessing")
    ax.plot(WORKERS, mpi_efficiency, marker="s", label="MPI")
    ax.axhline(1.0, linestyle="--", label="Ideal efficiency")
    ax.set_xscale("log", base=2)
    ax.set_xticks(WORKERS, labels=[str(w) for w in WORKERS])
    ax.set_xlabel("Workers / MPI ranks")
    ax.set_ylabel("Parallel efficiency per physical core")
    ax.set_ylim(0, max(1.1, max(mp_efficiency + mpi_efficiency) + 0.08))
    if 64 in WORKERS:
        ax.annotate("> 1 at 64: SMT throughput gain,\nnot superlinear speedup",
                    (64, mp_efficiency[-1]), textcoords="data",
                    xytext=(10, 0.55), fontsize=8,
                    arrowprops={"arrowstyle": "->", "color": "grey"})
    ax.set_title("Paired strong scaling: compute efficiency")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(OUTPUT / "paired_compute_efficiency.png", dpi=200)
    plt.close(fig)

    # External end-to-end wall time
    mp_external = values(rows, "mp_external_median_s")
    mpi_external = values(rows, "mpi_external_median_s")

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(WORKERS, mp_external, marker="o", label="Multiprocessing")
    ax.plot(WORKERS, mpi_external, marker="s", label="MPI")
    ax.set_xscale("log", base=2)
    ax.set_xticks(WORKERS, labels=[str(w) for w in WORKERS])
    ax.set_xlabel("Workers / MPI ranks")
    ax.set_ylabel("Median external wall time (seconds)")
    ax.set_title("Paired end-to-end wall time")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT / "paired_external_wall_time.png", dpi=200)
    plt.close(fig)

    print("Created:")
    print(OUTPUT / "paired_compute_speedup.png")
    print(OUTPUT / "paired_compute_efficiency.png")
    print(OUTPUT / "paired_external_wall_time.png")


if __name__ == "__main__":
    main()
