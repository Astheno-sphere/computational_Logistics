import math

import pytest

import pareto_plan as pp


OBJECTIVES = [("cost", "min"), ("access", "max")]


def candidate(cid, cost, access, violation=0.0):
    return {
        "id": cid,
        "objectives": {"cost": cost, "access": access},
        "constraint_violation": violation,
    }


def test_constrained_pareto_front_keeps_tradeoffs_and_drops_infeasible():
    candidates = [
        candidate("cheap", 1, 0.5),
        candidate("balanced", 2, 0.8),
        candidate("dominated", 3, 0.7),
        candidate("infeasible-best", 0.5, 1.0, violation=1.0),
    ]
    front = pp.pareto_front(candidates, OBJECTIVES)
    assert [c["id"] for c in front] == ["cheap", "balanced"]
    assert pp.dominates(candidates[0], candidates[3], OBJECTIVES)


def test_hypervolume_exact_for_two_objectives():
    # Rectangles to reference (3,3): union area = 2 + 2 - overlap 1 = 3.
    assert pp.hypervolume([(1, 2), (2, 1)], (3, 3)) == pytest.approx(3.0)
    assert pp.hypervolume([(4, 1)], (3, 3)) == 0.0


def test_crowding_gives_boundaries_infinity():
    front = [candidate("a", 1, 0.2), candidate("b", 2, 0.5), candidate("c", 3, 0.9)]
    distances = pp.crowding_distance(front, OBJECTIVES)
    assert math.isinf(distances[0]) and math.isinf(distances[2])
    assert distances[1] == pytest.approx(2.0)


def test_robust_metrics_regret_and_satisficing_hand_checked():
    outcomes = {
        "steady": {
            "s1": {"cost": 10, "access": 0.8},
            "s2": {"cost": 12, "access": 0.8},
        },
        "fragile": {
            "s1": {"cost": 8, "access": 0.9},
            "s2": {"cost": 13, "access": 0.5},
        },
    }
    metrics = pp.robust_metrics(
        outcomes, OBJECTIVES, thresholds={"cost": 15, "access": 0.75}
    )
    assert metrics["steady"]["satisficing_share"] == 1.0
    assert metrics["fragile"]["satisficing_share"] == 0.5
    assert metrics["steady"]["max_normalized_regret"] == pytest.approx(1.0)
    assert metrics["fragile"]["cost_worst"] == 13
    front = pp.robust_pareto(
        outcomes,
        OBJECTIVES,
        [("cost_mean", "min"), ("satisficing_share", "max")],
        thresholds={"cost": 15, "access": 0.75},
    )
    assert {c["id"] for c in front} == {"steady", "fragile"}


def test_nsga2_recovers_spread_on_known_front():
    def evaluate(x):
        return {"f1": x[0], "f2": 1.0 - math.sqrt(x[0])}

    result = pp.nsga2(
        evaluate,
        bounds=[(0.0, 1.0)],
        objectives=[("f1", "min"), ("f2", "min")],
        population_size=30,
        generations=35,
        seed=7,
        reference={"f1": 1.1, "f2": 1.1},
    )
    front = result["front"]
    assert result["evaluations"] == 30 * 36
    assert len(front) >= 10
    assert min(c["objectives"]["f1"] for c in front) < 0.08
    assert max(c["objectives"]["f1"] for c in front) > 0.85
    assert result["history"][-1]["hypervolume"] > result["history"][0]["hypervolume"]
    # Every returned front member lies on the analytic front by construction.
    for c in front:
        assert c["objectives"]["f2"] == pytest.approx(
            1.0 - math.sqrt(c["objectives"]["f1"])
        )
