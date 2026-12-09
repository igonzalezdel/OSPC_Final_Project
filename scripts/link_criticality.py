"""Rank the railway connections by the passenger impact of losing them.

Two views, both from the project's own data and metrics:

1. Single-link closure (deterministic): block each of the 63 connections on its
   own and measure disconnected station pairs, lost daily trips and extra
   passenger-minutes, with the same metrics as the Monte Carlo simulation.
2. Monte Carlo attribution: rebuild the simulation's scenarios with the same
   seeds as src/parallel.py and, for every connection, average the impact of
   the scenarios in which that connection was blocked.

The first view answers "which closure hurts most on its own"; the second adds
the effect of combined disruptions in the simulated workload. The NumPy kernel
is used for speed; its results equal the Python kernel's (docs/numpy_scaling.md).

Usage (repository root):
    python scripts/link_criticality.py --scenarios 110000 --out docs/link_criticality

AI use: written with assistance from Claude (Anthropic); reviewed by the team.
"""

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.numpy_version import floyd_warshall_numpy  # noqa: E402
from src.parallel import available_links, build_scenario  # noqa: E402
from src.railway_data import load_railway_data  # noqa: E402
from src.simulation import scenario_metrics  # noqa: E402

PARAMS = {  # defaults of src/parallel.py and src/scenarios.py
    "min_disruptions": 1, "max_disruptions": 3, "block_probability": 0.5,
    "min_delay": 5, "max_delay": 30,
}


def disruptions_of(links, seed, number, params):
    """Which links scenario `number` disrupts, and whether each is blocked.

    Draws random numbers in exactly the same order as build_scenario.
    """
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(number,)))
    n = rng.integers(params["min_disruptions"], params["max_disruptions"] + 1)
    chosen = rng.choice(len(links), size=n, replace=False)
    events = []
    for index in chosen:
        blocked = rng.random() < params["block_probability"]
        if not blocked:
            rng.integers(params["min_delay"], params["max_delay"] + 1)
        events.append((int(index), bool(blocked)))
    return events


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default="data/madrid_cercanias")
    parser.add_argument("--scenarios", type=int, default=110000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--out", type=Path, default=Path("docs/link_criticality"))
    args = parser.parse_args(argv)

    data = load_railway_data(args.data)
    network = np.asarray(data["network"], dtype=float)
    demand = np.asarray(data["demand"])
    names = data["station_names"]
    links = available_links(network)
    baseline = floyd_warshall_numpy(network)
    total_trips = int(demand[np.isfinite(baseline) & ~np.eye(len(names), dtype=bool)].sum())

    # 1. Single-link closure
    single = []
    for index, (i, j) in enumerate(links):
        closed = network.copy()
        closed[i, j] = closed[j, i] = np.inf
        metrics = scenario_metrics(baseline, floyd_warshall_numpy(closed), demand)
        single.append({"link": index, "from": names[i], "to": names[j], **metrics})

    # 2. Monte Carlo attribution
    n_links = len(links)
    blocked_count = np.zeros(n_links)
    blocked_lost = np.zeros(n_links)
    blocked_delay = np.zeros(n_links)
    for number in range(args.scenarios):
        events = disruptions_of(links, args.seed, number, PARAMS)
        if not any(blocked for _, blocked in events):
            continue
        scenario, n_dis, _ = build_scenario(network, links, args.seed, number, PARAMS)
        if n_dis != len(events):
            raise RuntimeError(f"scenario {number}: replay does not match build_scenario")
        metrics = scenario_metrics(baseline, floyd_warshall_numpy(scenario), demand)
        for index, blocked in events:
            if blocked:
                blocked_count[index] += 1
                blocked_lost[index] += metrics["lost_trips"]
                blocked_delay[index] += metrics["extra_delay_min"]

    for row in single:
        k = row["link"]
        c = blocked_count[k]
        row["mc_scenarios_blocked"] = int(c)
        row["mc_mean_lost_trips_when_blocked"] = blocked_lost[k] / c if c else 0.0
        row["mc_mean_extra_delay_min_when_blocked"] = blocked_delay[k] / c if c else 0.0

    single.sort(key=lambda r: (r["lost_trips"], r["extra_delay_min"]), reverse=True)
    for rank, row in enumerate(single, start=1):
        row["rank"] = rank

    args.out.mkdir(parents=True, exist_ok=True)
    fields = ["rank", "link", "from", "to", "disconnected_pairs", "lost_trips",
              "extra_delay_min", "mc_scenarios_blocked",
              "mc_mean_lost_trips_when_blocked", "mc_mean_extra_delay_min_when_blocked"]
    with open(args.out / "link_criticality.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in single:
            writer.writerow({k: (round(v, 2) if isinstance(v, float) else v)
                             for k, v in row.items() if k in fields})

    cut = sum(1 for r in single if r["disconnected_pairs"] > 0)
    print(f"{n_links} links; {cut} disconnect the network when closed alone; "
          f"total daily trips between connected pairs: {total_trips:,}")
    print(f"Top {args.top} single-link closures by lost daily trips:")
    for row in single[:args.top]:
        print(f"{row['rank']:>3}. {row['from']} - {row['to']}: "
              f"{row['lost_trips']:,} lost trips ({row['lost_trips'] / total_trips:.1%}), "
              f"{row['disconnected_pairs']} pairs cut, "
              f"{row['extra_delay_min']:,.0f} extra passenger-min; "
              f"MC mean when blocked {row['mc_mean_lost_trips_when_blocked']:,.0f} lost trips "
              f"({row['mc_scenarios_blocked']} scenarios)")
    detours = sorted((r for r in single if r["disconnected_pairs"] == 0),
                     key=lambda r: r["extra_delay_min"], reverse=True)
    print(f"Top 5 closures that keep the network connected, by extra passenger-minutes:")
    for row in detours[:5]:
        print(f"     {row['from']} - {row['to']}: {row['extra_delay_min']:,.0f} extra "
              f"passenger-min ({row['extra_delay_min'] / 60:,.0f} passenger-hours)")
    print(f"Wrote {args.out / 'link_criticality.csv'}")


if __name__ == "__main__":
    main()
