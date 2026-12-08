---
name: network-science
description: Diagnose spatial and operational networks with morphology, directed centrality, budget accessibility and link-removal vulnerability, using one engine-neutral directed-graph contract for streets, ferry/fairway links, ports, feeders and service dependencies. Use before routing, siting, resilience or digital-twin work when structure and critical links must be measured rather than eyeballed.
---

# network-science

`scripts/network_science.py` adds the urban-systems diagnostic layer that
`osm-network` deliberately does not own. It works on any directed graph whose
edges carry a positive cost (`travel_time`, `length`, or another named weight).

## What it measures

- **Morphology** — node/link density over the coordinate bounding box, mean
  link length, median circuity, intersection and dead-end shares, orientation
  entropy, and strong/weak component shares.
- **Centrality** — in/out degree, directed closeness in both directions, and
  node/edge betweenness. This is a space-syntax-style structural reading, not
  depthmapX segment angular analysis.
- **Accessibility** — nodes and weighted opportunities reachable from named
  origins inside explicit cost budgets.
- **Vulnerability** — conditional link-removal impact on an explicit or seeded
  OD set: reachable-share drop, common-pair cost increase, and efficiency loss.

## Use

```python
from network_science import accessibility, centrality, morphology, vulnerability

morphology(G, weight="travel_time")
centrality(G, weight="travel_time", sample_size=500, seed=42)
accessibility(G, origins=[depot], budgets=[900, 1800], weight="travel_time")
vulnerability(G, candidate_edges=[(u, v)], od_pairs=od_pairs)
```

CLI for a GraphML graph:

```bash
python scripts/network_science.py --graphml network.graphml --weight travel_time --top 20
```

## Interpretation rules

- Betweenness and closeness describe position in the supplied graph. They are
  not observed flows, demand, safety, or economic importance.
- Bounding-box density is comparative only. Do not report it as density inside
  an administrative boundary.
- Vulnerability is conditional on removing one link and holding demand, cost
  and behaviour fixed. It is not a failure probability or a full disruption
  simulation.
- Sampled betweenness and sampled OD pairs must report their sample size and
  seed. Exact calculation is the default on small graphs.
- Parallel edges collapse to the cheapest edge for the selected weight. If
  parallel services have different capacities or schedules, model them in the
  simulator rather than hiding them in this diagnostic layer.

## Cross-engine use

- `computational_Logistics`: street hierarchy, accessibility, critical links
  before VRP, siting and pathway analysis.
- `offshore_simulations`: port/fairway/ferry graph criticality before solver
  and SimPy replay; removal tests feed disruption scenarios, never replace
  metocean or trajectory validation.
- `NORA_BUILD_DAY`: a validated diagnostic module the decision compiler can
  call for transport, grid or service-network questions; outputs still pass
  through report gates and source labels.

## Tested (`tests/test_network_science.py`)

Parallel-edge collapse, directed closeness direction, morphology/circuity on a
known grid, weighted accessibility budgets, and bridge-link removal changing
reachability by the hand-computed share.
