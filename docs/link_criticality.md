# Which connections matter most: link criticality ranking

This answers the second half of the proposal's research question: **which connections should be protected or restored first?** It uses the same network, demand and impact metrics as the Monte Carlo simulation (`src/simulation.py`, `scenario_metrics`).

Raw results for all 63 connections: [link_criticality/link_criticality.csv](link_criticality/link_criticality.csv).

## Method

1. **Single-link closure.** Each of the 63 connections is blocked on its own, and the impact is measured against the undisrupted network: station pairs that lose every route, lost daily trips between those pairs, and extra passenger-minutes for trips that still have a route.
2. **Monte Carlo attribution.** The 110,000 scenarios of the final workload (seed 42) are rebuilt with the simulation's own seeds. For each connection, the impact of the scenarios in which it was blocked is averaged. This adds the effect of the one or two other disruptions that happen at the same time. The replay of which links each scenario disrupts was checked against the simulation output: identical for all 3,000 scenarios tested.

Demand is in trips per day (`data/madrid_cercanias/metadata.json`); 853,902 daily trips connect the 60 stations in the undisrupted network.

## Results

**40 of the 63 connections disconnect part of the network when closed alone.** The network is close to a tree: 60 stations and 63 connections leave only a few alternative routes, mostly in the central section.

### Closures that cut the network (ranked by lost daily trips)

| Rank | Connection | Station pairs cut | Lost daily trips | Share of all trips | Mean lost trips when blocked in the simulation |
|---:|---|---:|---:|---:|---:|
| 1 | Madrid-Atocha Cercanías – Asamblea de Madrid-Entrevías | 500 | 140,852 | 16.5% | 156,122 |
| 2 | Madrid-Atocha Cercanías – Embajadores | 500 | 131,497 | 15.4% | 148,484 |
| 3 | Asamblea de Madrid-Entrevías – El Pozo | 459 | 121,863 | 14.3% | 137,070 |
| 4 | Vallecas – El Pozo | 416 | 109,752 | 12.9% | 124,759 |
| 5 | Embajadores – Laguna | 459 | 106,753 | 12.5% | 122,296 |
| 6 | Aluche – Laguna | 416 | 95,346 | 11.2% | 111,915 |
| 7 | Vallecas – Santa Eugenia | 371 | 88,854 | 10.4% | 106,183 |
| 8 | Madrid-Villaverde Alto – Zarzaquemada | 224 | 87,831 | 10.3% | 106,643 |
| 9 | Vicálvaro – Santa Eugenia | 324 | 82,348 | 9.6% | 99,409 |
| 10 | Madrid-Villaverde Alto – Las Margaritas | 171 | 82,076 | 9.6% | 103,393 |

The simulated means are higher than the single closures because the other disruptions in the same scenario add their own losses. The order is almost the same, so the ranking is robust to combined disruptions.

### Closures that keep the network connected (ranked by extra travel time)

| Connection | Extra passenger-minutes per day | Passenger-hours per day |
|---|---:|---:|
| Madrid-Nuevos Ministerios – Madrid-Chamartín-Clara Campoamor | 6,085,730 | 101,429 |
| Méndez Álvaro P.V. – Delicias | 3,089,190 | 51,486 |
| Pirámides – Delicias | 2,592,729 | 43,212 |
| Madrid-Atocha Cercanías – Méndez Álvaro P.V. | 2,238,372 | 37,306 |
| Madrid-Príncipe Pío – Pirámides | 2,031,286 | 33,855 |

## Interpretation for an operator

- The **Atocha approaches** (to Asamblea de Madrid-Entrevías and to Embajadores) are the highest priority: each one, closed alone, cuts about a sixth of all daily trips. Protection, maintenance planning and replacement-bus capacity should start there.
- The **southern and eastern branches** (El Pozo, Vallecas, Santa Eugenia, Laguna, Villaverde Alto) follow. Each is the only rail connection into its branch, so a closure cuts the whole branch off.
- In the central section, closures rarely disconnect stations but cause long detours. **Nuevos Ministerios – Chamartín** is the most expensive of these, at about 100,000 extra passenger-hours per day if all its trips take the next-shortest rail route.

## Limitations

- The model has no buses, other modes or replacement services, so a cut pair counts as fully lost and detours assume every passenger stays on the train. Real losses would be lower for both.
- Demand is a gravity-model estimate fitted to 2018 boardings (see `data/README.md`), not observed journeys.
- Single-link closures ignore capacity: a detour that doubles the load on another line would in reality add more delay.

## Reproduce

From the repository root (about 1 minute on one core; uses the NumPy kernel, whose results equal the Python kernel's):

    python scripts/link_criticality.py --scenarios 110000 --out docs/link_criticality

## AI use

We added this analysis to answer the proposal's question of which connections matter most. Claude (Anthropic) drafted the script and this document at our request. We reviewed the method, ran the script (it is rerun by the fresh-clone check), checked that the numbers match its output and reviewed the interpretation.
