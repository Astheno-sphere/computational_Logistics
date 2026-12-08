#!/usr/bin/env python3
"""Robust multi-objective decision layer.

The module wraps domain solvers and simulators; it does not replace them.
Candidates arrive with named objectives, optional constraints (feasible when
every constraint value is <= 0), and optionally outcomes over uncertainty
scenarios.  The layer provides constrained Pareto sorting, crowding,
hypervolume, epsilon archiving, regret/robustness summaries and a seeded
real-coded NSGA-II search for continuous decision variables.

A Pareto front is a set of trade-offs, not a recommendation.  Preferences,
constraints and domain rechecking still decide what may be implemented.
"""
from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass


@dataclass(frozen=True)
class Objective:
    name: str
    direction: str = "min"  # "min" or "max"

    def __post_init__(self):
        if self.direction not in {"min", "max"}:
            raise ValueError("objective direction must be 'min' or 'max'")


def _objectives(objectives):
    result = []
    for item in objectives:
        if isinstance(item, Objective):
            result.append(item)
        elif isinstance(item, str):
            result.append(Objective(item))
        elif isinstance(item, dict):
            result.append(Objective(item["name"], item.get("direction", "min")))
        else:
            name, direction = item
            result.append(Objective(name, direction))
    if not result:
        raise ValueError("at least one objective is required")
    if len({o.name for o in result}) != len(result):
        raise ValueError("objective names must be unique")
    return result


def _values(candidate):
    values = candidate.get("objectives", candidate)
    if not isinstance(values, dict):
        raise TypeError("candidate objectives must be a mapping")
    return values


def vector(candidate, objectives):
    """Objective vector converted so smaller is always better."""
    objectives = _objectives(objectives)
    values = _values(candidate)
    result = []
    for objective in objectives:
        if objective.name not in values:
            raise KeyError(f"candidate is missing objective {objective.name!r}")
        value = float(values[objective.name])
        if not math.isfinite(value):
            raise ValueError(f"objective {objective.name!r} must be finite")
        result.append(value if objective.direction == "min" else -value)
    return tuple(result)


def constraint_violation(candidate):
    if "constraint_violation" in candidate:
        return max(0.0, float(candidate["constraint_violation"]))
    constraints = candidate.get("constraints", {}) or {}
    if isinstance(constraints, dict):
        values = constraints.values()
    else:
        values = constraints
    return sum(max(0.0, float(v)) for v in values)


def dominates(a, b, objectives):
    """Constrained dominance: feasible beats infeasible; then Pareto rules."""
    av, bv = constraint_violation(a), constraint_violation(b)
    if (av == 0) != (bv == 0):
        return av == 0
    if av and bv and av != bv:
        return av < bv
    x, y = vector(a, objectives), vector(b, objectives)
    return all(i <= j for i, j in zip(x, y)) and any(i < j for i, j in zip(x, y))


def nondominated_sort(candidates, objectives):
    """Return fronts as lists of candidate indices, best front first."""
    candidates = list(candidates)
    objectives = _objectives(objectives)
    dominated = [[] for _ in candidates]
    domination_count = [0] * len(candidates)
    fronts = [[]]
    for i, a in enumerate(candidates):
        for j, b in enumerate(candidates):
            if i == j:
                continue
            if dominates(a, b, objectives):
                dominated[i].append(j)
            elif dominates(b, a, objectives):
                domination_count[i] += 1
        if domination_count[i] == 0:
            fronts[0].append(i)
    rank = 0
    while fronts[rank]:
        next_front = []
        for i in fronts[rank]:
            for j in dominated[i]:
                domination_count[j] -= 1
                if domination_count[j] == 0:
                    next_front.append(j)
        rank += 1
        fronts.append(next_front)
    return [front for front in fronts if front]


def pareto_front(candidates, objectives, feasible_only=False):
    candidates = list(candidates)
    if feasible_only:
        candidates = [c for c in candidates if constraint_violation(c) == 0]
    if not candidates:
        return []
    return [candidates[i] for i in nondominated_sort(candidates, objectives)[0]]


def crowding_distance(candidates, objectives):
    """NSGA-II crowding distance for one front; boundary points get infinity."""
    candidates = list(candidates)
    objectives = _objectives(objectives)
    if len(candidates) <= 2:
        return [math.inf] * len(candidates)
    vectors = [vector(c, objectives) for c in candidates]
    distance = [0.0] * len(candidates)
    for dim in range(len(objectives)):
        order = sorted(range(len(candidates)), key=lambda i: vectors[i][dim])
        low, high = vectors[order[0]][dim], vectors[order[-1]][dim]
        distance[order[0]] = distance[order[-1]] = math.inf
        if high == low:
            continue
        for pos in range(1, len(order) - 1):
            i = order[pos]
            if distance[i] != math.inf:
                distance[i] += (
                    vectors[order[pos + 1]][dim] - vectors[order[pos - 1]][dim]
                ) / (high - low)
    return distance


def _nondominated_points(points):
    unique = sorted(set(points))
    return [
        p for p in unique
        if not any(q != p and all(a <= b for a, b in zip(q, p)) for q in unique)
    ]


def hypervolume(points, reference):
    """Exact hypervolume for minimisation points and a worse reference point."""
    reference = tuple(float(v) for v in reference)
    usable = []
    for point in points:
        point = tuple(float(v) for v in point)
        if len(point) != len(reference):
            raise ValueError("points and reference must have the same dimension")
        if all(v <= r for v, r in zip(point, reference)):
            usable.append(point)
    usable = _nondominated_points(usable)
    if not usable:
        return 0.0
    if len(reference) == 1:
        return reference[0] - min(p[0] for p in usable)
    usable.sort()
    total = 0.0
    for i, point in enumerate(usable):
        next_x = usable[i + 1][0] if i + 1 < len(usable) else reference[0]
        width = next_x - point[0]
        if width > 0:
            total += width * hypervolume(
                [p[1:] for p in usable[: i + 1]], reference[1:]
            )
    return total


def epsilon_archive(candidates, objectives, epsilon):
    """Pareto candidates thinned to one representative per epsilon grid cell."""
    objectives = _objectives(objectives)
    if isinstance(epsilon, dict):
        eps = [float(epsilon[o.name]) for o in objectives]
    elif isinstance(epsilon, (int, float)):
        eps = [float(epsilon)] * len(objectives)
    else:
        eps = [float(v) for v in epsilon]
    if len(eps) != len(objectives) or any(v <= 0 for v in eps):
        raise ValueError("epsilon must be positive for every objective")
    cells = {}
    for candidate in pareto_front(candidates, objectives):
        values = vector(candidate, objectives)
        key = tuple(math.floor(v / e) for v, e in zip(values, eps))
        score = sum(v / e for v, e in zip(values, eps))
        if key not in cells or score < cells[key][0]:
            cells[key] = (score, candidate)
    return [candidate for _score, candidate in cells.values()]


def _quantile(values, q):
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = q * (len(ordered) - 1)
    low, high = math.floor(pos), math.ceil(pos)
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def robust_metrics(outcomes, objectives, thresholds=None):
    """Summarise candidate outcomes over a common scenario ensemble.

    ``outcomes`` is ``{candidate_id: {scenario_id: {objective: value}}}``.
    Regret is normalised by the candidate range in each scenario/objective,
    so objectives with different units can be aggregated without hiding the
    raw per-objective metrics.
    """
    objectives = _objectives(objectives)
    if not outcomes:
        raise ValueError("at least one candidate outcome set is required")
    scenario_sets = [set(v) for v in outcomes.values()]
    scenarios = scenario_sets[0]
    if not scenarios or any(s != scenarios for s in scenario_sets):
        raise ValueError("all candidates must share the same non-empty scenario set")
    thresholds = thresholds or {}

    normalised = {}
    for candidate_id, by_scenario in outcomes.items():
        normalised[candidate_id] = {
            scenario: vector(values, objectives)
            for scenario, values in by_scenario.items()
        }

    regret = {candidate_id: [] for candidate_id in outcomes}
    regret_by_objective = {
        candidate_id: [[] for _ in objectives] for candidate_id in outcomes
    }
    for scenario in scenarios:
        for dim in range(len(objectives)):
            values = {
                candidate_id: normalised[candidate_id][scenario][dim]
                for candidate_id in outcomes
            }
            best, worst = min(values.values()), max(values.values())
            scale = worst - best
            for candidate_id, value in values.items():
                item = (value - best) / scale if scale else 0.0
                regret[candidate_id].append(item)
                regret_by_objective[candidate_id][dim].append(item)

    result = {}
    for candidate_id, by_scenario in outcomes.items():
        metrics = {
            "scenarios": len(scenarios),
            "mean_normalized_regret": statistics.fmean(regret[candidate_id]),
            "max_normalized_regret": max(regret[candidate_id]),
        }
        for dim, objective in enumerate(objectives):
            raw = [float(by_scenario[s][objective.name]) for s in scenarios]
            adverse = [normalised[candidate_id][s][dim] for s in scenarios]
            q90_adverse = _quantile(adverse, 0.90)
            metrics[f"{objective.name}_mean"] = statistics.fmean(raw)
            metrics[f"{objective.name}_median"] = statistics.median(raw)
            metrics[f"{objective.name}_worst"] = (
                max(raw) if objective.direction == "min" else min(raw)
            )
            metrics[f"{objective.name}_q90_adverse"] = (
                q90_adverse if objective.direction == "min" else -q90_adverse
            )
            metrics[f"{objective.name}_max_normalized_regret"] = max(
                regret_by_objective[candidate_id][dim]
            )
        if thresholds:
            satisfied = 0
            for scenario in scenarios:
                values = by_scenario[scenario]
                ok = True
                for objective in objectives:
                    if objective.name not in thresholds:
                        continue
                    value, threshold = float(values[objective.name]), float(
                        thresholds[objective.name]
                    )
                    ok &= value <= threshold if objective.direction == "min" else value >= threshold
                satisfied += bool(ok)
            metrics["satisficing_share"] = satisfied / len(scenarios)
        result[candidate_id] = metrics
    return result


def robust_pareto(outcomes, objectives, metric_specs, thresholds=None):
    """Pareto front over selected robust metrics, e.g. mean/worst/regret."""
    metrics = robust_metrics(outcomes, objectives, thresholds=thresholds)
    candidates = [
        {"id": candidate_id, "objectives": values, "metrics": values}
        for candidate_id, values in metrics.items()
    ]
    return pareto_front(candidates, metric_specs)


def _evaluate_candidate(evaluate, x):
    result = evaluate(list(x))
    if isinstance(result, dict) and "objectives" in result:
        candidate = dict(result)
    elif isinstance(result, dict):
        candidate = {"objectives": result}
    else:
        raise TypeError("evaluate must return an objectives mapping or candidate mapping")
    candidate["x"] = list(x)
    return candidate


def _sbx(a, b, bounds, rng, eta=15.0):
    children = []
    for x1, x2, (low, high) in zip(a, b, bounds):
        if rng.random() > 0.9 or abs(x1 - x2) < 1e-14:
            children.append((x1, x2))
            continue
        if x1 > x2:
            x1, x2 = x2, x1
        beta = 1.0 + 2.0 * (x1 - low) / max(x2 - x1, 1e-14)
        alpha = 2.0 - beta ** (-(eta + 1.0))
        u = rng.random()
        beta_q = (u * alpha) ** (1.0 / (eta + 1.0)) if u <= 1.0 / alpha else (
            1.0 / (2.0 - u * alpha)
        ) ** (1.0 / (eta + 1.0))
        c1 = 0.5 * ((x1 + x2) - beta_q * (x2 - x1))
        beta = 1.0 + 2.0 * (high - x2) / max(x2 - x1, 1e-14)
        alpha = 2.0 - beta ** (-(eta + 1.0))
        u = rng.random()
        beta_q = (u * alpha) ** (1.0 / (eta + 1.0)) if u <= 1.0 / alpha else (
            1.0 / (2.0 - u * alpha)
        ) ** (1.0 / (eta + 1.0))
        c2 = 0.5 * ((x1 + x2) + beta_q * (x2 - x1))
        children.append((min(high, max(low, c1)), min(high, max(low, c2))))
    return [c[0] for c in children], [c[1] for c in children]


def _mutate(x, bounds, rng, eta=20.0):
    result = list(x)
    probability = 1.0 / len(bounds)
    for i, (low, high) in enumerate(bounds):
        if rng.random() >= probability:
            continue
        delta1 = (result[i] - low) / (high - low)
        delta2 = (high - result[i]) / (high - low)
        u = rng.random()
        if u <= 0.5:
            xy = 1.0 - delta1
            value = 2.0 * u + (1.0 - 2.0 * u) * xy ** (eta + 1.0)
            delta_q = value ** (1.0 / (eta + 1.0)) - 1.0
        else:
            xy = 1.0 - delta2
            value = 2.0 * (1.0 - u) + 2.0 * (u - 0.5) * xy ** (eta + 1.0)
            delta_q = 1.0 - value ** (1.0 / (eta + 1.0))
        result[i] = min(high, max(low, result[i] + delta_q * (high - low)))
    return result


def _select(population, objectives, size):
    selected = []
    for front in nondominated_sort(population, objectives):
        members = [population[i] for i in front]
        if len(selected) + len(members) <= size:
            selected.extend(members)
            continue
        distances = crowding_distance(members, objectives)
        order = sorted(range(len(members)), key=lambda i: -distances[i])
        selected.extend(members[i] for i in order[: size - len(selected)])
        break
    return selected


def nsga2(evaluate, bounds, objectives, population_size=40, generations=40,
          seed=42, reference=None):
    """Seeded real-coded NSGA-II over continuous bounded variables."""
    objectives = _objectives(objectives)
    bounds = [(float(low), float(high)) for low, high in bounds]
    if not bounds or any(high <= low for low, high in bounds):
        raise ValueError("each bound must satisfy low < high")
    if population_size < 4 or generations < 0:
        raise ValueError("population_size must be at least 4 and generations non-negative")
    rng = random.Random(seed)
    population = [
        _evaluate_candidate(evaluate, [rng.uniform(low, high) for low, high in bounds])
        for _ in range(population_size)
    ]
    evaluations = population_size
    history = []

    def record(generation):
        if reference is None:
            return
        ref = vector({"objectives": reference}, objectives)
        front = pareto_front(population, objectives, feasible_only=True)
        history.append({
            "generation": generation,
            "hypervolume": hypervolume(
                [vector(c, objectives) for c in front], ref
            ),
            "front_size": len(front),
        })

    record(0)
    for generation in range(1, generations + 1):
        offspring = []
        while len(offspring) < population_size:
            parents = rng.sample(population, 2)
            children = _sbx(parents[0]["x"], parents[1]["x"], bounds, rng)
            for child in children:
                if len(offspring) < population_size:
                    offspring.append(
                        _evaluate_candidate(evaluate, _mutate(child, bounds, rng))
                    )
        evaluations += len(offspring)
        population = _select(population + offspring, objectives, population_size)
        record(generation)
    return {
        "population": population,
        "front": pareto_front(population, objectives),
        "evaluations": evaluations,
        "history": history,
        "seed": seed,
    }
