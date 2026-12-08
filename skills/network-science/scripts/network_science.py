#!/usr/bin/env python3
"""Network-science diagnostics for spatial and operational graphs.

This module is deliberately engine-neutral.  The same directed graph contract
can describe streets, ferry and fairway links, port calls, energy feeders or
service dependencies, provided every edge carries a non-negative cost such as
``travel_time`` or ``length``.

It implements four complementary views:

* morphology: density, circuity, intersections, dead ends and orientation;
* centrality: directed in/out closeness and node/edge betweenness;
* accessibility: reachable nodes and opportunities inside cost budgets;
* vulnerability: the change in reachability and travel cost after removing
  candidate links.

Centrality is a structural diagnostic, not observed demand.  Vulnerability is
a conditional removal test, not a failure probability.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from collections import Counter

import networkx as nx


def _edge_items(G):
    if G.is_multigraph():
        return ((u, v, d) for u, v, _k, d in G.edges(keys=True, data=True))
    return ((u, v, d) for u, v, d in G.edges(data=True))


def _cost(data, weight):
    value = data.get(weight, data.get("length", 1.0))
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"edge cost {weight!r} must be finite and positive, got {value!r}")
    return value


def simplify_graph(G, weight="travel_time"):
    """Return a DiGraph retaining the cheapest parallel edge for ``weight``.

    Node attributes are copied.  The selected edge keeps its attributes and
    receives the validated numeric cost under ``weight``.
    """
    H = nx.DiGraph()
    H.add_nodes_from((n, dict(d)) for n, d in G.nodes(data=True))
    for u, v, d in _edge_items(G):
        cost = _cost(d, weight)
        if H.has_edge(u, v) and H[u][v][weight] <= cost:
            continue
        attrs = dict(d)
        attrs[weight] = cost
        H.add_edge(u, v, **attrs)
    return H


def _undirected_degree(G):
    degree = Counter()
    pairs = set()
    for u, v in G.edges():
        if u == v:
            continue
        pair = frozenset((u, v))
        if pair in pairs:
            continue
        pairs.add(pair)
        degree[u] += 1
        degree[v] += 1
    for n in G.nodes:
        degree.setdefault(n, 0)
    return degree, pairs


def morphology(G, weight="travel_time"):
    """Summarise graph form without pretending that a bounding box is a city.

    Densities use the coordinate bounding box and are therefore comparative
    diagnostics, not administrative-area densities.  Coordinates are assumed
    to be projected metres when present.
    """
    H = simplify_graph(G, weight=weight)
    degree, undirected_pairs = _undirected_degree(H)
    lengths = []
    circuities = []
    bearings = []
    for u, v, d in H.edges(data=True):
        length = float(d.get("length", d[weight]))
        lengths.append(length)
        a, b = H.nodes[u], H.nodes[v]
        if "x" in a and "y" in a and "x" in b and "y" in b:
            dx, dy = float(b["x"]) - float(a["x"]), float(b["y"]) - float(a["y"])
            straight = math.hypot(dx, dy)
            if straight > 0:
                circuities.append(length / straight)
                bearings.append(math.atan2(dy, dx) % math.pi)

    xs = [float(d["x"]) for _n, d in H.nodes(data=True) if "x" in d]
    ys = [float(d["y"]) for _n, d in H.nodes(data=True) if "y" in d]
    area_km2 = None
    if len(xs) == len(H) and len(ys) == len(H) and H.number_of_nodes() > 1:
        area = (max(xs) - min(xs)) * (max(ys) - min(ys)) / 1e6
        area_km2 = area if area > 0 else None

    orientation_entropy = None
    if bearings:
        bins = 18
        counts = Counter(min(bins - 1, int(b / math.pi * bins)) for b in bearings)
        probs = [c / len(bearings) for c in counts.values()]
        orientation_entropy = -sum(p * math.log(p) for p in probs) / math.log(bins)

    n = H.number_of_nodes()
    largest_strong = max((len(c) for c in nx.strongly_connected_components(H)), default=0)
    largest_weak = max((len(c) for c in nx.weakly_connected_components(H)), default=0)
    return {
        "nodes": n,
        "directed_edges": H.number_of_edges(),
        "undirected_links": len(undirected_pairs),
        "bbox_area_km2": area_km2,
        "node_density_per_km2": (n / area_km2 if area_km2 else None),
        "link_density_km_per_km2": (
            sum(lengths) / 1000 / area_km2 if area_km2 else None
        ),
        "mean_edge_length_m": statistics.fmean(lengths) if lengths else None,
        "median_circuity": statistics.median(circuities) if circuities else None,
        "intersection_share_degree_ge_3": (
            sum(1 for d in degree.values() if d >= 3) / n if n else None
        ),
        "dead_end_share_degree_1": (
            sum(1 for d in degree.values() if d == 1) / n if n else None
        ),
        "orientation_entropy_0_1": orientation_entropy,
        "largest_strong_component_share": largest_strong / n if n else None,
        "largest_weak_component_share": largest_weak / n if n else None,
    }


def centrality(G, weight="travel_time", sample_size=None, seed=42):
    """Directed node and edge centrality.

    ``closeness_in`` measures how easily other nodes reach a node;
    ``closeness_out`` measures how easily it reaches others.  Betweenness is
    exact unless ``sample_size`` is smaller than the node count, in which case
    NetworkX uses a seeded source sample.
    """
    H = simplify_graph(G, weight=weight)
    n = H.number_of_nodes()
    k = sample_size if sample_size is not None and sample_size < n else None
    node_betweenness = nx.betweenness_centrality(
        H, k=k, normalized=True, weight=weight, seed=seed
    )
    edge_betweenness = nx.edge_betweenness_centrality(
        H, k=k, normalized=True, weight=weight, seed=seed
    )
    closeness_in = nx.closeness_centrality(H, distance=weight)
    closeness_out = nx.closeness_centrality(H.reverse(copy=False), distance=weight)
    nodes = [
        {
            "node": node,
            "in_degree": H.in_degree(node),
            "out_degree": H.out_degree(node),
            "betweenness": node_betweenness[node],
            "closeness_in": closeness_in[node],
            "closeness_out": closeness_out[node],
        }
        for node in H.nodes
    ]
    edges = [
        {"source": u, "target": v, "betweenness": value, weight: H[u][v][weight]}
        for (u, v), value in edge_betweenness.items()
    ]
    nodes.sort(key=lambda r: (-r["betweenness"], str(r["node"])))
    edges.sort(key=lambda r: (-r["betweenness"], str(r["source"]), str(r["target"])))
    return {
        "weight": weight,
        "betweenness_sample_size": k,
        "nodes": nodes,
        "edges": edges,
    }


def accessibility(G, origins, budgets, weight="travel_time",
                  opportunity_attr="opportunities"):
    """Reachable nodes/opportunities from each origin inside each budget."""
    H = simplify_graph(G, weight=weight)
    budgets = [float(b) for b in budgets]
    if any(b < 0 for b in budgets):
        raise ValueError("accessibility budgets must be non-negative")
    opportunities = {
        n: float(d.get(opportunity_attr, 1.0)) for n, d in H.nodes(data=True)
    }
    total_opportunities = sum(opportunities.values())
    rows = []
    for origin in origins:
        if origin not in H:
            raise KeyError(f"origin {origin!r} is not in the graph")
        distances = nx.single_source_dijkstra_path_length(H, origin, weight=weight)
        for budget in budgets:
            reached = [n for n, dist in distances.items() if dist <= budget]
            reached_opportunities = sum(opportunities[n] for n in reached)
            rows.append({
                "origin": origin,
                "budget": budget,
                "reachable_nodes": len(reached),
                "reachable_node_share": len(reached) / H.number_of_nodes(),
                "reachable_opportunities": reached_opportunities,
                "reachable_opportunity_share": (
                    reached_opportunities / total_opportunities
                    if total_opportunities else None
                ),
            })
    return rows


def _od_pairs(H, od_pairs=None, max_pairs=2000, seed=42):
    if od_pairs is not None:
        pairs = [(u, v) for u, v in od_pairs if u != v]
    else:
        pairs = [(u, v) for u in H.nodes for v in H.nodes if u != v]
        if len(pairs) > max_pairs:
            pairs = random.Random(seed).sample(pairs, max_pairs)
    if not pairs:
        raise ValueError("at least one origin-destination pair is required")
    missing = sorted({n for pair in pairs for n in pair if n not in H}, key=str)
    if missing:
        raise KeyError(f"OD nodes not in graph: {missing!r}")
    return pairs


def _pair_distances(H, pairs, weight):
    origins = sorted({u for u, _v in pairs}, key=str)
    by_origin = {
        origin: nx.single_source_dijkstra_path_length(H, origin, weight=weight)
        for origin in origins
    }
    return {(u, v): by_origin[u].get(v) for u, v in pairs}


def _distance_metrics(distances):
    reachable = [d for d in distances.values() if d is not None]
    return {
        "reachable_share": len(reachable) / len(distances),
        "mean_cost_reachable": statistics.fmean(reachable) if reachable else None,
        "efficiency": statistics.fmean(
            [1.0 / d if d is not None and d > 0 else 0.0 for d in distances.values()]
        ),
    }


def vulnerability(G, candidate_edges=None, od_pairs=None, weight="travel_time",
                  max_pairs=2000, candidate_limit=50, seed=42):
    """Rank candidate links by conditional removal impact on OD pairs.

    The OD set is explicit when supplied.  Otherwise all ordered pairs are
    used for small graphs and a seeded sample for larger ones.  Candidate
    edges default to all links on small graphs and the highest-betweenness
    links on larger ones.
    """
    H = simplify_graph(G, weight=weight)
    pairs = _od_pairs(H, od_pairs=od_pairs, max_pairs=max_pairs, seed=seed)
    if candidate_edges is None:
        if H.number_of_edges() <= candidate_limit:
            candidate_edges = list(H.edges())
        else:
            ranked = centrality(H, weight=weight, seed=seed)["edges"]
            candidate_edges = [
                (r["source"], r["target"]) for r in ranked[:candidate_limit]
            ]
    candidate_edges = [tuple(edge) for edge in candidate_edges]
    missing = [edge for edge in candidate_edges if not H.has_edge(*edge)]
    if missing:
        raise KeyError(f"candidate edges not in graph: {missing!r}")

    baseline_distances = _pair_distances(H, pairs, weight)
    baseline = _distance_metrics(baseline_distances)
    rows = []
    for edge in candidate_edges:
        reduced = H.copy()
        reduced.remove_edge(*edge)
        distances = _pair_distances(reduced, pairs, weight)
        metrics = _distance_metrics(distances)
        common = [
            (baseline_distances[p], distances[p])
            for p in pairs
            if baseline_distances[p] is not None and distances[p] is not None
        ]
        mean_increase_pct = None
        if common:
            before = statistics.fmean(a for a, _b in common)
            after = statistics.fmean(b for _a, b in common)
            mean_increase_pct = (after / before - 1.0) * 100 if before else None
        rows.append({
            "source": edge[0],
            "target": edge[1],
            "reachable_share": metrics["reachable_share"],
            "reachable_share_drop": baseline["reachable_share"] - metrics["reachable_share"],
            "mean_cost_reachable": metrics["mean_cost_reachable"],
            "common_pair_mean_cost_increase_pct": mean_increase_pct,
            "efficiency_loss_pct": (
                (1.0 - metrics["efficiency"] / baseline["efficiency"]) * 100
                if baseline["efficiency"] else None
            ),
        })
    rows.sort(key=lambda r: (
        -r["reachable_share_drop"],
        -(r["efficiency_loss_pct"] or 0.0),
        -(r["common_pair_mean_cost_increase_pct"] or 0.0),
        str(r["source"]),
        str(r["target"]),
    ))
    return {
        "weight": weight,
        "od_pairs": len(pairs),
        "baseline": baseline,
        "candidate_edges": rows,
    }


def report(G, weight="travel_time", top=20, sample_size=None,
           vulnerability_candidates=20, seed=42):
    """Combined JSON-ready diagnostic report (node IDs stringified)."""
    cent = centrality(G, weight=weight, sample_size=sample_size, seed=seed)
    candidates = [
        (r["source"], r["target"])
        for r in cent["edges"][:vulnerability_candidates]
    ]
    vuln = vulnerability(
        G, candidate_edges=candidates, weight=weight, seed=seed
    ) if candidates else None

    def clean(value):
        if isinstance(value, dict):
            return {str(k): clean(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [clean(v) for v in value]
        if isinstance(value, (str, int, float, bool)) or value is None:
            return value
        return str(value)

    return clean({
        "morphology": morphology(G, weight=weight),
        "centrality": {
            "weight": cent["weight"],
            "betweenness_sample_size": cent["betweenness_sample_size"],
            "top_nodes": cent["nodes"][:top],
            "top_edges": cent["edges"][:top],
        },
        "vulnerability": vuln,
    })


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graphml", required=True, help="directed graph in GraphML")
    parser.add_argument("--weight", default="travel_time")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--sample-size", type=int)
    parser.add_argument("--vulnerability-candidates", type=int, default=20)
    args = parser.parse_args(argv)
    graph = nx.read_graphml(args.graphml)
    result = report(
        graph,
        weight=args.weight,
        top=args.top,
        sample_size=args.sample_size,
        vulnerability_candidates=args.vulnerability_candidates,
    )
    json.dump(result, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
