# AI USE AND REFERENCES
#
# This script was developed with assistance from Claude (Anthropic).
# AI assistance was used to choose the summary statistics (median with
# min-max spread over repetitions), the time decomposition into busy
# and idle time, and the plot layout. It was tested by the author on
# the Experiment E results from haskell (jobs 42386-42388).
#
# References:
# https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.groupby.html
# https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.errorbar.html

"""Summarize Experiment E (chunk size x CPU pinning) from runs.csv.

Writes:
    <out>/summary.csv                  one row per (workers, chunks, pinned)
    <plots>/chunk_experiment_compute_s.png   compute time vs chunks per worker
    <plots>/chunk_experiment_busy_idle.png   compute time split into busy and idle

Usage:
    python scripts/analyze_chunk_experiment.py \
        --runs results/chunk_experiment/runs.csv \
        --out results/chunk_experiment --plots docs/plots
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PIN_COLOR = {0: "#f47230", 1: "#257de0"}
PIN_LABEL = {0: "unpinned", 1: "pinned"}
TEXT = "#333333"
GRID = "#e5e5e5"


def summarize(runs):
    runs = runs.copy()
    runs["idle_mean_s"] = runs["compute_s"] - runs["busy_mean_s"]
    keys = ["workers", "chunks_per_worker", "pinned"]
    g = runs.groupby(keys)
    out = g.agg(
        reps=("compute_s", "size"),
        compute_median_s=("compute_s", "median"),
        compute_min_s=("compute_s", "min"),
        compute_max_s=("compute_s", "max"),
        busy_mean_median_s=("busy_mean_s", "median"),
        idle_mean_median_s=("idle_mean_s", "median"),
        tail_median_s=("tail_s", "median"),
        utilization_median=("utilization", "median"),
        imbalance_median=("imbalance_max_over_mean", "median"),
        shared_cores_median=("cores_shared_by_2plus_workers", "median"),
        moved_workers_median=("workers_that_moved_cpu", "median"),
        node_load_median=("node_load_1m", "median"),
    ).reset_index()

    # Relative to the 8-worker run of the same configuration.
    base = out[out["workers"] == out["workers"].min()].set_index(
        ["chunks_per_worker", "pinned"])["compute_median_s"]
    w0 = out["workers"].min()
    out["efficiency_vs_8w"] = [
        (base[(c, p)] * w0) / (t * w)
        for c, p, t, w in zip(out["chunks_per_worker"], out["pinned"],
                              out["compute_median_s"], out["workers"])
    ]
    # Pinned speedup over unpinned at the same workers and chunks.
    unp = out[out["pinned"] == 0].set_index(
        ["workers", "chunks_per_worker"])["compute_median_s"]
    out["speedup_vs_unpinned"] = [
        unp[(w, c)] / t
        for w, c, t in zip(out["workers"], out["chunks_per_worker"],
                           out["compute_median_s"])
    ]
    return out.round(4)


def style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#999999")
    ax.tick_params(colors=TEXT, labelsize=9)


def plot_compute(summary, path):
    workers = sorted(summary["workers"].unique())
    fig, axes = plt.subplots(1, len(workers), figsize=(4 * len(workers), 3.6))
    for ax, w in zip(axes, workers):
        sub = summary[summary["workers"] == w]
        for p in (0, 1):
            s = sub[sub["pinned"] == p].sort_values("chunks_per_worker")
            x = s["chunks_per_worker"]
            y = s["compute_median_s"]
            err = [y - s["compute_min_s"], s["compute_max_s"] - y]
            ax.errorbar(x, y, yerr=err, color=PIN_COLOR[p], linewidth=2,
                        marker="o", markersize=6, capsize=3,
                        label=PIN_LABEL[p])
            ax.annotate(PIN_LABEL[p], (x.iloc[-1], y.iloc[-1]),
                        xytext=(6, 0), textcoords="offset points",
                        va="center", fontsize=8, color=TEXT)
        ax.set_xscale("log", base=2)
        ax.set_xticks([1, 4, 16, 64])
        ax.set_xticklabels(["1", "4", "16", "64"])
        ax.set_xlim(0.7, 160)
        ax.set_ylim(0, None)
        ax.set_title(f"{w} workers", fontsize=10, color=TEXT)
        ax.set_xlabel("chunks per worker", fontsize=9, color=TEXT)
        style(ax)
    axes[0].set_ylabel("compute time (s), median, min-max", fontsize=9,
                       color=TEXT)
    axes[0].legend(frameon=False, fontsize=8, loc="lower left")
    fig.suptitle("Pool compute time, 100k scenarios, haskell, 5 reps",
                 fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_busy_idle(summary, path):
    rows = summary.sort_values(["workers", "chunks_per_worker", "pinned"])
    labels, busy, idle, colors = [], [], [], []
    for _, r in rows.iterrows():
        labels.append(f"{int(r.workers)}w c{int(r.chunks_per_worker)}\n"
                      f"{'pin' if r.pinned else 'no pin'}")
        busy.append(r.busy_mean_median_s)
        idle.append(r.idle_mean_median_s)
        colors.append(PIN_COLOR[int(r.pinned)])
    fig, ax = plt.subplots(figsize=(14, 4))
    x = range(len(labels))
    ax.bar(x, busy, color=colors, width=0.8, edgecolor="white",
           linewidth=1)
    ax.bar(x, idle, bottom=busy, color="#cccccc", width=0.8,
           edgecolor="white", linewidth=1)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=6.5)
    ax.set_ylabel("seconds per worker (median)", fontsize=9, color=TEXT)
    ax.set_title("Compute time split: mean busy time per worker (color) "
                 "+ idle time (gray)", fontsize=10, color=TEXT)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=PIN_COLOR[0], label="busy, unpinned"),
                       Patch(color=PIN_COLOR[1], label="busy, pinned"),
                       Patch(color="#cccccc", label="idle")],
              frameon=False, fontsize=8)
    style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", default="results/chunk_experiment/runs.csv")
    ap.add_argument("--out", default="results/chunk_experiment")
    ap.add_argument("--plots", default="docs/plots")
    args = ap.parse_args()

    runs = pd.read_csv(args.runs)
    checks = runs[["check_lost_trips", "check_extra_delay_min"]].drop_duplicates()
    print(f"{len(runs)} runs, distinct result checksums: {len(checks)}")
    if len(checks) != 1:
        raise SystemExit("results differ between configurations")

    summary = summarize(runs)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    Path(args.plots).mkdir(parents=True, exist_ok=True)
    summary.to_csv(Path(args.out) / "summary.csv", index=False)
    plot_compute(summary, Path(args.plots) / "chunk_experiment_compute_s.png")
    plot_busy_idle(summary, Path(args.plots) / "chunk_experiment_busy_idle.png")

    cols = ["workers", "chunks_per_worker", "pinned", "compute_median_s",
            "busy_mean_median_s", "tail_median_s", "utilization_median",
            "shared_cores_median", "efficiency_vs_8w", "speedup_vs_unpinned"]
    print(summary[cols].to_string(index=False))


if __name__ == "__main__":
    main()
