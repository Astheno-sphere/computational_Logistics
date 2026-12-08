import networkx as nx
import pytest

import network_science as ns


def two_way_line():
    G = nx.MultiDiGraph()
    for i in range(4):
        G.add_node(i, x=float(i * 100), y=0.0, opportunities=float(i + 1))
    for i in range(3):
        for u, v in ((i, i + 1), (i + 1, i)):
            G.add_edge(u, v, length=100.0, travel_time=10.0)
    # A slower parallel service must not replace the cheapest diagnostic edge.
    G.add_edge(1, 2, length=150.0, travel_time=99.0)
    return G


def test_parallel_edges_collapse_to_cheapest_cost():
    H = ns.simplify_graph(two_way_line(), weight="travel_time")
    assert H[1][2]["travel_time"] == 10.0
    assert H.number_of_edges() == 6


def test_directed_closeness_distinguishes_in_from_out():
    G = nx.DiGraph()
    G.add_nodes_from([1, 2, 3])
    G.add_edge(1, 2, travel_time=1.0, length=1.0)
    G.add_edge(2, 3, travel_time=1.0, length=1.0)
    rows = {r["node"]: r for r in ns.centrality(G)["nodes"]}
    assert rows[1]["closeness_out"] > rows[1]["closeness_in"] == 0
    assert rows[3]["closeness_in"] > rows[3]["closeness_out"] == 0
    assert rows[2]["betweenness"] == pytest.approx(0.5)


def test_morphology_and_accessibility_on_known_line():
    G = two_way_line()
    m = ns.morphology(G)
    assert m["nodes"] == 4
    assert m["undirected_links"] == 3
    assert m["median_circuity"] == pytest.approx(1.0)
    assert m["dead_end_share_degree_1"] == pytest.approx(0.5)
    assert m["largest_strong_component_share"] == 1.0

    rows = ns.accessibility(G, origins=[0], budgets=[10, 30])
    assert rows[0]["reachable_nodes"] == 2
    assert rows[0]["reachable_opportunities"] == 3.0  # nodes 0 and 1: 1 + 2
    assert rows[1]["reachable_opportunity_share"] == 1.0


def test_bridge_removal_drops_reachability_by_hand_computed_share():
    G = nx.DiGraph()
    # Two directed triangles joined by one two-way bridge: 2 <-> 3.
    for u, v in [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (2, 3), (3, 2)]:
        G.add_edge(u, v, travel_time=1.0, length=1.0)
    result = ns.vulnerability(G, candidate_edges=[(2, 3)])
    assert result["baseline"]["reachable_share"] == 1.0
    row = result["candidate_edges"][0]
    # Removing 2->3 strands the 3 left nodes from the 3 right nodes:
    # 9 of 30 ordered OD pairs become unreachable.
    assert row["reachable_share_drop"] == pytest.approx(9 / 30)
    assert row["efficiency_loss_pct"] > 0


def test_nonpositive_cost_fails_loudly():
    G = nx.DiGraph()
    G.add_edge(1, 2, travel_time=0.0, length=1.0)
    with pytest.raises(ValueError, match="finite and positive"):
        ns.simplify_graph(G)
