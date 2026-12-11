"""Final scaling, overhead and Amdahl analysis.

Reads only tracked CSVs in docs/timings/ and writes:
  docs/timings/amdahl_summary.csv   one row per worker count (Python kernel)
  docs/timings/amdahl_fits.csv      fitted serial fractions and overhead model
  docs/timings/amdahl_crosscheck.csv pilot (unpinned) vs final (pinned) per scenario
  docs/timings/amdahl_numpy_weak.csv NumPy kernel and weak-scaling summaries
  docs/plots/amdahl_speedup_fit.png
  docs/plots/amdahl_overhead.png
  docs/plots/amdahl_karp_flatt.png

Run from the repository root:
  python scripts/analyze_amdahl.py
"""
# AI USE: written with support from Claude (Anthropic), which drafted the
# script at my request from the timing CSVs our team committed (Amdahl fit,
# Karp-Flatt, overhead breakdown, cost tables and plots). I chose what the
# analysis had to cover from the assignment and our task board, reviewed the
# results and checked them against the CSVs.

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

TIMINGS = Path("docs/timings")
PLOTS = Path("docs/plots")

# Reference palette, categorical slots 1-3 in fixed order.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def sequential_baseline():
    """Median compute and elapsed of the 110,000-scenario sequential job 43417."""
    seq = pd.read_csv(TIMINGS / "final_sequential_validation.csv")
    assert set(seq["slurm_job_id"]) == {43417}
    assert set(seq["scenarios"]) == {110000} and len(seq) == 5
    return seq["compute_s"].median(), seq["elapsed_s"].median()


def amdahl(p, f):
    return 1.0 / (f + (1.0 - f) / p)


def fit_serial_fraction(p, speedup):
    (f,), cov = curve_fit(amdahl, p, speedup, p0=[0.01], bounds=(0.0, 1.0))
    return f, float(np.sqrt(cov[0, 0]))


def karp_flatt(p, speedup):
    out = np.full(len(p), np.nan)
    mask = p > 1
    out[mask] = (p[mask] / speedup[mask] - 1.0) / (p[mask] - 1.0)
    return out


def style(ax):
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED)


def main():
    seq_compute, seq_elapsed = sequential_baseline()

    reps = pd.read_csv(TIMINGS / "paired_campaign_repetitions.csv")
    assert (reps.groupby("workers").size() == 5).all()
    grouped = reps.groupby("workers")
    med = grouped.median(numeric_only=True)
    low = grouped.min(numeric_only=True)
    high = grouped.max(numeric_only=True)
    p = med.index.to_numpy(dtype=float)
    # 64 workers ran on the same 32 physical cores (two hardware threads per
    # core), so cost and efficiency are per physical core, and the Amdahl and
    # Karp-Flatt models are fitted only to the 1-32 runs (one core per worker).
    cores = np.minimum(p, 32)
    physical = p <= 32

    summary = pd.DataFrame({"workers": med.index})
    fits = []
    for impl, label in (("mp", "multiprocessing"), ("mpi", "MPI")):
        for metric, base in (("compute", seq_compute), ("elapsed", seq_elapsed)):
            col = f"{impl}_{metric}_s"
            speedup = base / med[col].to_numpy()
            summary[f"{impl}_{metric}_median_s"] = med[col].to_numpy()
            summary[f"{impl}_{metric}_spread_pct"] = (
                (high[col] - low[col]) / med[col] * 100
            ).to_numpy()
            summary[f"{impl}_{metric}_speedup"] = speedup
            summary[f"{impl}_{metric}_efficiency_per_core"] = speedup / cores
            kf = karp_flatt(p, speedup)
            kf[~physical] = np.nan
            summary[f"{impl}_{metric}_karp_flatt"] = kf
            f, f_se = fit_serial_fraction(p[physical], speedup[physical])
            fits.append({
                "implementation": label,
                "metric": metric,
                "sequential_baseline_s": base,
                "fitted_serial_fraction": f,
                "standard_error": f_se,
                "max_speedup_1_over_f": 1.0 / f,
                "predicted_speedup_64": amdahl(64, f),
                "measured_speedup_64_smt": speedup[~physical][0],
            })

    # Overhead of the pool itself, separate from the sequential code.
    summary["mp_pool_startup_median_s"] = med["mp_pool_startup_s"].to_numpy()
    summary["mp_startup_share_of_elapsed_pct"] = (
        med["mp_pool_startup_s"] / med["mp_elapsed_s"] * 100
    ).to_numpy()
    summary["mp_relative_speedup_vs_pool1"] = (
        med["mp_elapsed_s"].iloc[0] / med["mp_elapsed_s"]
    ).to_numpy()
    summary["mpi_comm_median_s"] = med["mpi_comm_s"].to_numpy()
    summary["mpi_rank_imbalance_median_pct"] = med["mpi_rank_imbalance_pct"].to_numpy()
    summary["mpi_launch_overhead_median_s"] = (
        med["mpi_external_wall_s"] - med["mpi_elapsed_s"]
    ).to_numpy()
    summary["node_load_median_mp"] = med["node_load_before_mp"].to_numpy()
    summary["node_load_median_mpi"] = med["node_load_before_mpi"].to_numpy()

    summary["physical_cores"] = cores
    # Resource cost: physical cores held x elapsed time.
    summary["mp_core_seconds"] = cores * med["mp_elapsed_s"].to_numpy()
    summary["mp_core_seconds_vs_sequential"] = summary["mp_core_seconds"] / seq_elapsed

    # Linear model of pool start-up: startup = a + b * workers.
    startup_all = med["mp_pool_startup_s"].to_numpy()
    b, a = np.polyfit(p[physical], startup_all[physical], 1)
    fits.append({
        "implementation": "multiprocessing",
        "metric": "pool_startup_linear_fit",
        "sequential_baseline_s": np.nan,
        "fitted_serial_fraction": np.nan,
        "standard_error": np.nan,
        "max_speedup_1_over_f": np.nan,
        "predicted_speedup_64": np.nan,
        "startup_intercept_s": a,
        "startup_per_worker_s": b,
        "predicted_startup_64_s": a + b * 64,
        "measured_startup_64_s": startup_all[~physical][0],
    })

    # Pilot (Nov 16, 100,000 scenarios, no pinning) vs final pinned campaign,
    # compared per 1,000 scenarios because the workloads differ.
    pilot = pd.read_csv(TIMINGS / "strong_scaling_haskell.csv")
    pilot = pilot[pilot["implementation"] == "multiprocessing"]
    pilot_med = pilot.groupby("workers")["elapsed_s"].median()
    shared = med.index[physical]
    cross = pd.DataFrame({
        "workers": shared,
        "pilot_unpinned_ms_per_1000": (pilot_med.loc[shared] / 100000 * 1e6).to_numpy(),
        "final_pinned_ms_per_1000": (med["mp_elapsed_s"].loc[shared] / 110000 * 1e6).to_numpy(),
    })
    cross["pinned_faster_x"] = (
        cross["pilot_unpinned_ms_per_1000"] / cross["final_pinned_ms_per_1000"]
    )
    cross["pilot_efficiency_vs_pool1"] = (
        pilot_med.iloc[0] / pilot_med.loc[shared] / shared
    ).to_numpy()

    # NumPy kernel (final v2 sweep) and weak scaling (Python kernel).
    npy = pd.read_csv(TIMINGS / "final_numpy_scaling_v2.csv")
    assert set(npy["scenarios"]) == {110000} and set(npy["kernel"]) == {"numpy"}
    nmed = npy.groupby("workers").median(numeric_only=True)
    nw = nmed.index.to_numpy(dtype=float)
    rel = nmed["elapsed_s"].iloc[0] / nmed["elapsed_s"].to_numpy()
    f_np, f_np_se = fit_serial_fraction(nw, rel)
    fits.append({
        "implementation": "multiprocessing, NumPy kernel",
        "metric": "elapsed vs NumPy pool(1)",
        "sequential_baseline_s": nmed["elapsed_s"].iloc[0],
        "fitted_serial_fraction": f_np,
        "standard_error": f_np_se,
        "max_speedup_1_over_f": 1.0 / f_np,
        "predicted_speedup_64": amdahl(64, f_np),
    })
    weak = pd.read_csv(TIMINGS / "weak_scaling_haskell.csv")
    wmed = weak.groupby("workers")["elapsed_s"].median()
    extra = pd.DataFrame({
        "workers": nmed.index,
        "numpy_elapsed_median_s": nmed["elapsed_s"].to_numpy(),
        "numpy_compute_median_s": nmed["compute_s"].to_numpy(),
        "numpy_startup_median_s": nmed["pool_startup_s"].to_numpy(),
        "numpy_startup_share_pct": (nmed["pool_startup_s"] / nmed["elapsed_s"] * 100).to_numpy(),
        "numpy_speedup_vs_pool1": rel,
        "numpy_speedup_vs_python_sequential": seq_elapsed / nmed["elapsed_s"].to_numpy(),
        "numpy_core_seconds": nw * nmed["elapsed_s"].to_numpy(),
        "weak_elapsed_median_s": wmed.loc[nmed.index].to_numpy(),
        "weak_efficiency": (wmed.iloc[0] / wmed.loc[nmed.index]).to_numpy(),
    })
    extra.round(4).to_csv(TIMINGS / "amdahl_numpy_weak.csv", index=False)

    summary.round(4).to_csv(TIMINGS / "amdahl_summary.csv", index=False)
    pd.DataFrame(fits).round(6).to_csv(TIMINGS / "amdahl_fits.csv", index=False)
    cross.round(4).to_csv(TIMINGS / "amdahl_crosscheck.csv", index=False)

    PLOTS.mkdir(parents=True, exist_ok=True)
    fit_lookup = {(r["implementation"], r["metric"]): r for r in fits}
    grid = np.geomspace(1, 64, 200)

    # 1. Speedup with Amdahl fit (compute and elapsed, multiprocessing; MPI compute).
    fig, ax = plt.subplots(figsize=(7, 4.6))
    style(ax)
    ax.plot(grid, grid, color=MUTED, linestyle=":", linewidth=1.5, label="Ideal")
    series = [
        ("mp_compute_speedup", ("multiprocessing", "compute"), BLUE, "o", "Pool, compute"),
        ("mp_elapsed_speedup", ("multiprocessing", "elapsed"), ORANGE, "s", "Pool, elapsed (incl. start-up)"),
        ("mpi_compute_speedup", ("MPI", "compute"), AQUA, "D", "MPI, compute"),
    ]
    for col, key, color, marker, label in series:
        f = fit_lookup[key]["fitted_serial_fraction"]
        ax.plot(p[physical], summary[col][physical], color=color, marker=marker,
                markersize=7, linewidth=0, label=f"{label}: f = {f * 100:.2f}%")
        ax.plot(p[~physical], summary[col][~physical], color=color, marker=marker,
                markersize=8, linewidth=0, markerfacecolor="white", markeredgewidth=2)
        ax.plot(grid, amdahl(grid, f), color=color, linewidth=2, alpha=0.8,
                linestyle="--" if key[0] == "MPI" else "-")
    ax.axvline(32, color=GRID, linewidth=1)
    ax.text(34, 2.2, "64 workers on\n32 cores (SMT),\nhollow markers;\nfit uses 1-32 only",
            color=MUTED, fontsize=8)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    ax.set_xticks([1, 2, 4, 8, 16, 32, 64], labels=["1", "2", "4", "8", "16", "32", "64"])
    ax.set_yticks([1, 2, 4, 8, 16, 32, 64], labels=["1", "2", "4", "8", "16", "32", "64"])
    ax.set_xlabel("Workers / ranks (1-32: one physical core each)", color=INK)
    ax.set_ylabel("Speedup vs sequential (job 43417)", color=INK)
    ax.set_title("Strong scaling, 110,000 scenarios: measured points and Amdahl fit",
                 color=INK, fontsize=11)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(PLOTS / "amdahl_speedup_fit.png", dpi=200)
    plt.close(fig)

    # 2. Where the pool's elapsed time goes, as share of elapsed.
    fig, ax = plt.subplots(figsize=(7, 4.2))
    style(ax)
    pp = p[physical]
    ideal = seq_compute / pp
    extra_compute = med["mp_compute_s"].to_numpy()[physical] - ideal
    startup = startup_all[physical]
    elapsed_phys = med["mp_elapsed_s"].to_numpy()[physical]
    x = np.arange(len(pp))
    w = 0.6
    ax.bar(x, extra_compute, w, color=BLUE, label="Compute above ideal (T_seq / p)",
           edgecolor="white", linewidth=2)
    ax.bar(x, startup, w, bottom=extra_compute, color=ORANGE, label="Pool start-up",
           edgecolor="white", linewidth=2)
    for xi, total, el in zip(x, extra_compute + startup, elapsed_phys):
        ax.text(xi, total + 0.08, f"{total / el * 100:.1f}%\nof run", ha="center",
                fontsize=8, color=INK)
    ax.set_xticks(x, labels=[str(int(v)) for v in pp])
    ax.set_xlabel("Workers", color=INK)
    ax.set_ylabel("Seconds lost vs perfect scaling", color=INK)
    ax.set_title("Multiprocessing: time lost to overhead, by source", color=INK, fontsize=11)
    ax.set_ylim(0, max(extra_compute + startup) * 1.3)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(PLOTS / "amdahl_overhead.png", dpi=200)
    plt.close(fig)

    # 3. Karp-Flatt experimentally determined serial fraction.
    fig, ax = plt.subplots(figsize=(7, 4.2))
    style(ax)
    for col, color, marker, label in (
        ("mp_compute_karp_flatt", BLUE, "o", "Pool, compute"),
        ("mp_elapsed_karp_flatt", ORANGE, "s", "Pool, elapsed"),
        ("mpi_compute_karp_flatt", AQUA, "D", "MPI, compute"),
    ):
        ax.plot(p[1:][physical[1:]], summary[col].iloc[1:][physical[1:]] * 100, color=color, marker=marker,
                markersize=7, linewidth=2, label=label)
    ax.set_xscale("log", base=2)
    ax.set_xticks([2, 4, 8, 16, 32], labels=["2", "4", "8", "16", "32"])
    ax.set_xlabel("Workers / ranks", color=INK)
    ax.set_ylabel("Karp-Flatt serial fraction e (%)", color=INK)
    ax.set_title("Karp-Flatt metric: falls with p for compute, rises at 32 for pool elapsed",
                 color=INK, fontsize=11)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(PLOTS / "amdahl_karp_flatt.png", dpi=200)
    plt.close(fig)

    pd.set_option("display.width", 200)
    print(f"Sequential baseline: compute {seq_compute:.4f} s, elapsed {seq_elapsed:.4f} s")
    print(pd.DataFrame(fits).to_string(index=False))
    print(summary[["workers", "mp_compute_speedup", "mp_elapsed_speedup",
                   "mpi_compute_speedup", "mp_compute_karp_flatt",
                   "mp_elapsed_karp_flatt", "mp_startup_share_of_elapsed_pct",
                   "mp_core_seconds_vs_sequential"]].round(4).to_string(index=False))
    print(cross.round(4).to_string(index=False))
    print(extra.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
