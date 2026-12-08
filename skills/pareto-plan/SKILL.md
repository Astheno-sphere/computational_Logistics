---
name: pareto-plan
description: Robust multi-objective decision layer around domain solvers and simulators, with constrained Pareto sorting, crowding, exact hypervolume, epsilon archiving, scenario regret and satisficing metrics, and seeded NSGA-II search. Use when cost, emissions, accessibility, delay, unmet demand, risk or regret must be traded off explicitly rather than collapsed into one hidden score.
---

# pareto-plan

`scripts/pareto_plan.py` is the shared decision layer for computational
logistics, offshore operations and NORA-style decision cards. Domain engines
still own feasibility and physics; this module owns trade-off accounting.

## Candidate contract

```python
candidate = {
    "id": "package-a",
    "objectives": {"cost": 12.0, "emissions": 4.0, "accessibility": 0.82},
    "constraints": {"budget": -1.0},  # feasible when every value <= 0
}
objectives = [("cost", "min"), ("emissions", "min"), ("accessibility", "max")]
```

## What it provides

- constrained nondominated sorting and Pareto fronts;
- NSGA-II crowding distance and seeded real-coded NSGA-II;
- exact hypervolume against a stated reference point;
- epsilon-grid archiving for large fronts;
- scenario metrics: mean, median, worst, adverse q90, normalised regret,
  maximum regret and satisficing share;
- robust Pareto selection over chosen metrics such as mean cost, worst
  emissions and maximum regret.

## Rules

- A Pareto front is not a recommendation. State preferences, constraints and
  the reference point before selecting a candidate.
- Every surviving candidate is rechecked by its domain solver/simulator.
  Evolutionary search proposes; it does not certify feasibility.
- Scenario regret requires a common scenario ensemble. Do not compare
  candidates evaluated on different futures as if they were paired.
- Normalised regret is for aggregation across units. Always retain raw
  objective metrics beside it.
- Report population, generations, evaluations and seed for NSGA-II. A larger
  hypervolume is meaningful only against the same reference point.

## Cross-engine use

- `computational_Logistics`: pathways and siting across cost, emissions,
  accessibility, acceptance and regret.
- `offshore_simulations`: fleet/routing programmes across cost, unmet demand,
  delay, emissions and resilience; candidates return to solver + SimPy replay.
- `NORA_BUILD_DAY`: alternatives for a Decision Card, with live/cache/synthetic
  labels and gates preserved.

## Tested (`tests/test_pareto_plan.py`)

Known constrained fronts, exact two-objective hypervolume, crowding boundary
behaviour, hand-computed scenario regret/satisficing, and seeded NSGA-II on a
known convex bi-objective front.
