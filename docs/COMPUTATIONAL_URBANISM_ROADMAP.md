# Computational Urbanism → three-engine absorption roadmap

Date: 2026-12-09  
Scope: `computational_Logistics`, `offshore_simulations`, `NORA_BUILD_DAY`

## Source boundary

The published table of contents is used only as a capability map. No paid-book
text, code or chapter paraphrase is copied. Every module below is to be built
from open primary sources and open-licensed libraries, with its own theory
card, tests, benchmark and failure modes. This follows the existing rule in
`computational_Logistics/docs/CHECKLIST.md`.

## Verdict

Yes, all three engines can improve materially, but not by importing an urban
design catalogue wholesale. The valuable transfer is a shared systems layer:

```text
World graph + live state
  -> scenario / intervention
  -> solver + agent/discrete-event simulator
  -> uncertainty ensemble
  -> validator and provenance gate
  -> decision card / film / parametric design interface
```

The three repositories should keep different jobs:

- **computational_Logistics** is the urban/regional systems laboratory:
  behaviour, accessibility, morphology, pathways and design interfaces.
- **offshore_simulations** is the operations and physics engine: routing,
  fleets, queues, metocean forcing, trajectory contracts and validated films.
- **NORA_BUILD_DAY** is the decision compiler: it consumes validated modules
  and live/cached Norwegian data, then refuses unsupported numbers. It should
  not become the research playground before the 16 December event.

## What already exists

### computational_Logistics

Already built/tested in the local repo: OSMnx/GeoPandas road graphs, terrain and
EV energy, discrete-choice estimation, agent-based transport, DMDU ensembles,
VRP and LP/MIP optimisation, Grasshopper data trees/Hops, MATSim bridge and
visual narrative. The checklist already mapped the Computational Urbanism
parts; most advanced items were planned rather than implemented.

### offshore_simulations

Already built/tested or catalogued: GeoPandas/OSMnx worlds, PyVRP/Pyomo/HiGHS,
SimPy replay, weather/metocean work, trajectory contracts, validation gates,
report-only numbers and the evidence renderer. Missing as first-class modules:
network morphology/centrality/vulnerability, Pareto search, hybrid agent
behaviour, generative disruption scenarios, ML surrogates/CV and live twin
state.

### NORA_BUILD_DAY

Already present: Norwegian connectors with live/cache/synthetic labels,
schemas, circuit breaker, battle tests, deterministic evals, split-half
selection, gates and Decision Card direction. Missing as validated reusable
modules: spatial network diagnostics, robust Pareto search, hybrid simulation,
environmental process models and a true state-synchronised twin.

## Capability map

| Topic | computational_Logistics | offshore_simulations | NORA_BUILD_DAY | Priority |
|---|---|---|---|---|
| Cities/regions as complex systems | Behaviour + accessibility + pathways | Ports, fleets, weather and queues as coupled system | Cross-company problem framing | P1 theory |
| GeoPandas/OSMnx spatial workflows | Already core | Already core | Add spatial inputs behind schemas | P1 |
| Space syntax / centrality | **Network-science module added 2026-12-09** | Fairway, ferry and port criticality | Transport/grid/service criticality diagnostic | P1 |
| Urban morphology | Network morphology added; building/block morphology remains | Port/coastal settlement form where it affects operations | Only when a company problem needs it | P2 |
| Rhino/Grasshopper parametric modelling | Existing Hops/data-tree layer; live Rhino still pending | Optional geometry/massing interface, not solver truth | Presentation/interface only | P2 |
| Generative grammars, L-systems, CA | Scenario and settlement/service pattern generator | Disruption, demand and network-topology generator | Adversarial scenario generator | P2 |
| Multi-objective evolutionary optimisation | Robust pathways and siting Pareto fronts | Fleet, routing, emissions, delay and resilience fronts | Decision alternatives with regret | **P1 next** |
| Agent-based modelling | Already present; deepen calibration | Crew/passenger/vessel/helicopter behaviour hybridised with SimPy | Company-specific agents only with evidence | P1/P2 |
| Environmental simulation | Solar, wind, thermal, EV winter energy | Metocean first; Ladybug/Honeybee are not substitutes offshore | Energy, grid, weather and climate process models | P1 |
| ML/DL | Forecast, surrogate and learned-routing benchmarks | Weather/demand forecast and fast surrogate | Forecast modules with uncertainty and fallback | P2 |
| Computer vision | Satellite/street-view land-use and asset extraction | Satellite/AIS/port activity perception | Only with labelled data and audit trail | P3 |
| Urban computing / big data | GTFS, traffic, registers, sensors | AIS, weather, port and operations streams | Norwegian live/cache data fabric | P1 |
| Digital twin | Regional mobility state + what-if | Vessel/port/weather state + what-if | Decision twin with event log and gates | P2 |
| CityEngine | Reject proprietary dependency; use open procedural tools | Reject | Reject | — |
| Integrated workflow / publishing | Theory cards, benchmarks, plates | Paper reproduction and films | Decision cards and public proof | P1 |

## Build order

### 0. Network science — first slice done

Added `computational_Logistics/skills/network-science` with morphology,
directed centrality, accessibility budgets and link-removal vulnerability.
Acceptance: hand-checked tests plus a run on the synthetic Molde graph. The
same graph contract can be consumed by offshore and NORA without copying
urban-design assumptions into either engine.

Remaining in this layer: building/block morphology with momepy, segment
angular analysis if a research question needs true space-syntax measures, and
demand-weighted centrality once observed flows exist.

### 1. Robust Pareto decision layer — next

Build one shared interface around existing solvers rather than replacing them:

- objectives and constraints declared explicitly;
- epsilon-archive / nondominated filtering;
- NSGA-II/III or Platypus/pymoo search where the problem is not exactly
  solvable;
- hypervolume, spacing and constraint-violation reporting;
- regret and robustness evaluated over the uncertainty ensemble;
- every candidate rechecked by the domain solver/simulator before it reaches
  a decision card or film.

First proofs: computational pathways (cost, emissions, accessibility,
acceptance), offshore fleet programme (cost, unmet flights, delay, emissions),
NORA alternatives (benefit, cost, risk, regret). A Pareto front is not a
recommendation until preferences and constraints are stated.

### 2. Hybrid agent + discrete-event simulation

Keep the engines honest about which formalism owns which behaviour:

- Mesa/agent models for heterogeneous people, firms, crews and adaptive rules;
- SimPy for queues, berths, chargers, maintenance and resource contention;
- MATSim/SUMO only where road-traffic assignment is the question;
- calibration targets and held-out checks named before parameters are tuned.

Offshore should not replace trajectory/SimPy truth with decorative agents.
NORA should not invent company agents without behavioural evidence.

### 3. Environmental forcing layer

Use the right physics per domain:

- offshore: wind, waves, current, visibility, icing and vessel/helicopter
  operating limits from metocean sources;
- computational logistics: terrain, solar, wind, thermal comfort and winter
  EV energy;
- NORA: weather, spot price, hydrology/grid and emissions process models.

Every forcing field needs source, timestamp, spatial resolution, units,
missing-data policy and validation against observations.

### 4. Generative scenario grammar

Use shape grammars, L-systems and cellular automata as constrained scenario
generators, not decoration:

- network growth, closure and degradation patterns;
- settlement/service-location patterns;
- demand shocks and cascading disruption sequences;
- adversarial cases that search for solver or policy failure.

Generated scenarios must be labelled synthetic, constrained by observed
ranges, and scored for plausibility before entering an ensemble.

### 5. ML, forecasting and computer vision

Admit ML only behind a measurement contract:

- forecast/surrogate models report held-out error and uncertainty;
- learned routing is benchmarked against PyVRP/OR-Tools/exact checks;
- CV extraction keeps source imagery, labels, confidence and human audit;
- no ML output overrides a solver, simulator or observed record silently.

### 6. Digital twin state layer

A twin is not a 3D view. Minimum contract:

1. timestamped state ingestion (AIS, GTFS, traffic, grid, weather, assets);
2. identity and provenance for every state change;
3. replay from an event log;
4. what-if branches that never mutate observed state;
5. stale-data alarms and synthetic/live labels;
6. validation against the next observed state.

### 7. Parametric design interface

Rhino/Grasshopper, QGIS, COMPAS, Blender and deck.gl/kepler.gl are interfaces
to the validated core. Geometry can be generated procedurally, but numbers in
the geometry still come from report objects. CityEngine is not adopted because
the core must remain open and reproducible.

Rayon Maps is adopted as the CAD/site-plan front end, not as simulation truth:
select an area and layers, export DXF, audit layers/scale/extent with the
`rayon-maps` skill, bind the export to place/WGS84 bbox/CRS in a manifest, then
join it to attributed OSM/Entur/Kartverket graph data for network science,
Pareto search and simulation. The shared integration contract is
`docs/MAP_PACKAGE.md`: Rayon is the MapPackage
`site_context` layer in computational_Logistics, an optional Worlds v2
presentation layer in offshore, and a precomputed L0 layer in NORA. Kartverket
remains primary for DTM/addresses/place names; blocked hosts are handled by
allowed-executor fetch/cache or labelled DEM fallback, never by upgrading
Rayon geometry into authoritative terrain. The first proof is a Molde export
compared against the existing Molde world before any film or decision uses it.

## Academic layer for every module

No module is absorbed until it has:

- a theory card: claim, assumptions, primary references and scope limits;
- runnable code on a real or explicitly synthetic case;
- tests against hand calculations, an independent implementation, a paper
  table or held-out observations;
- a benchmark with runtime and failure modes;
- an exercise or worked example that another person can reproduce;
- provenance and licence recorded.

## Freeze rule for NORA

Before 16 December, NORA may consume only modules that are already tested and
table-relevant. The event is a forcing deadline, not a reason to churn the
architecture. New research layers land first in computational_Logistics or
offshore_simulations, then transfer through the shared contract.
