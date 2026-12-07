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
WORKERS = [1, 2, 4, 8, 16, 32]


def read_summary():
    with INPUT.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    rows.sort(key=lambda row: int(row["workers"]))

    if [int(row["workers"]) for row in rows] != WORKERS:
        raise ValueError("Expected exactly the six configurations: 1, 2, 4, 8, 16, 32")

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
    ax.plot(WORKERS, WORKERS, linestyle="--", label="Ideal linear speedup")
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
    ax.set_ylabel("Parallel efficiency")
    ax.set_ylim(0, 1.1)
    ax.set_title("Paired strong scaling: compute efficiency")
    ax.grid(True, alpha=0.3)
    ax.legend()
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
