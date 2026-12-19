import math

import pytest

from conftest import GRID
import osm_network as on


@pytest.fixture(scope="module")
def flat():
    return on.build(osm=GRID)


def hill_fn(G, height=60.0, sigma=350.0):
    xs = [d["x"] for _, d in G.nodes(data=True)]
    ys = [d["y"] for _, d in G.nodes(data=True)]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return lambda x, y: height * math.exp(-(((x - cx) / sigma) ** 2 + ((y - cy) / sigma) ** 2))


def test_projected_to_utm32n_and_connected(flat):
    s = on.summary(flat)
    assert s["crs"].upper() == "EPSG:32632"
    assert s["strongly_connected"]


def test_footway_removed(flat):
    assert all(on._hwy(d) != "footway" for *_, d in flat.edges(data=True))


def test_non_highway_ways_are_not_roads(tmp_path):
    # real OSM extracts carry buildings and coastline as ways; none of them may become a road
    xml = GRID.read_text() if hasattr(GRID, "read_text") else open(GRID).read()
    building = ('<way id="990001"><nd ref="1"/><nd ref="9"/><nd ref="2"/><nd ref="1"/>'
                '<tag k="building" v="yes"/></way>\n</osm>')
    f = tmp_path / "with_building.osm"
    f.write_text(xml.replace("</osm>", building))
    G = on.load(osm=str(f))
    assert all(on._hwy(d) is not None for *_, d in G.edges(data=True))


def test_oneway_has_no_reverse_edge(flat):
    oneway = [(u, v) for u, v, d in flat.edges(data=True) if d.get("oneway")]
    assert oneway, "the grid has a one-way street"
    for u, v in oneway:
        assert not flat.has_edge(v, u)


def test_flat_energy_matches_hand_calculation():
    veh = on.Vehicle(mass_kg=3500, crr=0.01, cda=2.2, eta=0.85)
    v = 50 / 3.6
    force = 3500 * 9.81 * 0.01 + 0.5 * 1.225 * 2.2 * v * v
    assert veh.edge_energy_kwh(1000, 0.0, 50) == pytest.approx(force * 1000 / 0.85 / 3.6e6)


def test_uphill_costs_more_than_downhill_and_regen_is_partial():
    veh = on.Vehicle()
    up, down = veh.edge_energy_kwh(500, 0.08, 30), veh.edge_energy_kwh(500, -0.08, 30)
    assert up > 0 > down
    assert abs(down) < up                   # a there-and-back loop always costs energy


def test_terrain_changes_least_energy_route_but_not_least_length():
    G = on.build(osm=GRID)
    H = on.add_costs(on.add_terrain(on.load(osm=GRID), elevation_fn=hill_fn(G)))
    o, d = on.nearest(G, 7.1592, 62.7375), on.nearest(G, 7.1826, 62.7483)
    assert on.route(H, o, d, "length")["length_m"] == pytest.approx(on.route(G, o, d, "length")["length_m"])
    e_hill = on.route(H, o, d, "energy_kwh")
    assert e_hill["energy_kwh"] <= on.route_totals(H, on.route(G, o, d, "energy_kwh")["nodes"])["energy_kwh"] + 1e-9


def test_energy_route_is_optimal_against_bellman_ford_on_all_pairs():
    """Least-energy routing with negative (downhill) edges, checked against an independent
    Bellman-Ford over every reachable target."""
    import networkx as nx
    G = on.build(osm=GRID)
    H = on.add_costs(on.add_terrain(on.load(osm=GRID), elevation_fn=hill_fn(G, height=120)))
    assert any(d["energy_kwh"] < 0 for *_, d in H.edges(data=True)), "test needs downhill regen edges"
    src = next(iter(H.nodes))
    dist = nx.single_source_bellman_ford_path_length(H, src, weight=on._min_weight("energy_kwh"))
    for t in list(H.nodes)[1:12]:
        assert on.route(H, src, t, "energy_kwh")["energy_kwh"] == pytest.approx(dist[t], abs=1e-6)


def test_gdal_export_converts_to_a_routable_graph(tmp_path):
    # an ogr2ogr-style OSM export: two roads sharing a junction vertex, tags partly in other_tags,
    # 100+ points marking the export box, and a long ferry line far outside it that must be dropped
    import json
    import gdal_osm_to_xml as g
    feats = [{"type": "Feature", "properties": {"highway": "residential", "other_tags": '"oneway"=>"no","maxspeed"=>"30"'},
              "geometry": {"type": "LineString", "coordinates": [[7.000, 63.000], [7.002, 63.000]]}},
             {"type": "Feature", "properties": {"highway": "residential", "other_tags": None},
              "geometry": {"type": "LineString", "coordinates": [[7.002, 63.000], [7.002, 63.002]]}},
             {"type": "Feature", "properties": {"highway": None, "other_tags": '"route"=>"ferry"'},
              "geometry": {"type": "LineString", "coordinates": [[10.0, 63.4], [10.1, 63.5]]}}]
    feats += [{"type": "Feature", "properties": {"amenity": "bench"},
               "geometry": {"type": "Point", "coordinates": [7.0 + 0.002 * i / 120, 63.0 + 0.002 * i / 120]}}
              for i in range(121)]
    src = tmp_path / "export.geojsonl"
    src.write_text("\n".join(json.dumps(f) for f in feats))
    out = g.convert(str(src), str(tmp_path / "export.osm"))
    assert out["ways"] == 2                       # the far ferry is dropped
    G = on.load(osm=str(tmp_path / "export.osm"))
    assert G.number_of_nodes() == 3               # the shared vertex became one junction
    assert any(d.get("maxspeed") == "30" for *_, d in G.edges(data=True))   # other_tags parsed



def _parallel_graph(order=("fast", "short", "eco")):
    import networkx as nx
    G = nx.MultiDiGraph()
    G.add_node(1, elevation=0.0)
    G.add_node(2, elevation=5.0)
    G.add_node(3, elevation=5.0)
    options = {"fast": (80, 4, 6), "short": (10, 12, 3), "eco": (60, 15, -2)}
    for k in order:
        length, elapsed, energy = options[k]
        G.add_edge(1, 2, key=k, length=length, travel_time=elapsed, energy_kwh=energy)
    G.add_edge(2, 3, key=0, length=20, travel_time=3, energy_kwh=3)
    return G


@pytest.mark.parametrize("weight,key,totals", [
    ("travel_time", "fast", (100, 7, 9)),
    ("length", "short", (30, 15, 6)),
    ("energy_kwh", "eco", (80, 18, 1)),
])
def test_parallel_route_costs_and_edge_identity_match_the_objective(weight, key, totals):
    G = _parallel_graph()
    result = on.route(G, 1, 3, weight)
    assert result["nodes"] == [1, 2, 3]
    assert result["edges"] == [[1, 2, key], [2, 3, 0]]
    assert tuple(result[k] for k in ("length_m", "travel_time_s", "energy_kwh")) == totals
    replay = on.route_totals(G, result["nodes"], edges=result["edges"])
    assert replay == on.route_totals(G, result["nodes"], weight=weight)
    assert result["climb_m"] == 5


def test_parallel_tie_is_independent_of_edge_insertion_order():
    for order in (("fast", "short", "eco"), ("eco", "short", "fast")):
        G = _parallel_graph(order)
        for key in G[1][2]:
            G[1][2][key]["energy_kwh"] = 1.0
        assert on.route(G, 1, 3, "energy_kwh")["edges"][0][-1] == "eco"


def test_route_replay_rejects_invalid_edge_sequence_or_nonfinite_weight():
    G = _parallel_graph()
    with pytest.raises(ValueError, match="count"):
        on.route_totals(G, [1, 2, 3], edges=[[1, 2, "fast"]])
    with pytest.raises(ValueError, match="node path"):
        on.route_totals(G, [1, 2], edges=[[2, 3, 0]])
    G[1][2]["eco"]["energy_kwh"] = float("nan")
    with pytest.raises(ValueError, match="non-finite"):
        on.route(G, 1, 2, "energy_kwh")
