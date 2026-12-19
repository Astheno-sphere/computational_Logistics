import json
import re

import networkx as nx
import pytest
from shapely.geometry import LineString
from conftest import GRID
import osm_network as on
import route_explorer as explorer


def parallel_graph():
    G = nx.MultiDiGraph(crs="EPSG:32632")
    G.add_node(1, x=10.0, y=10.0, elevation=5.0)
    G.add_node(2, x=20.0, y=10.0, elevation=0.0)
    G.add_node(3, x=30.0, y=10.0, elevation=3.0)
    # The reverse-oriented eco curve must be drawn using its own physical edge.
    for key, length, time, energy, geometry in [
        ("fast", 20, 4, 6, LineString([(10, 10), (15, 20), (20, 10)])),
        ("short", 10, 12, 3, None),
        ("eco", 18, 15, -2, LineString([(20, 10), (15, 2), (10, 10)])),
    ]:
        data = dict(length=length, travel_time=time, energy_kwh=energy)
        if geometry is not None:
            data["geometry"] = geometry
        G.add_edge(1, 2, key=key, **data)
    G.add_edge(2, 3, key=0, length=10, travel_time=3, energy_kwh=3)
    return G


def test_selected_edge_geometry_and_totals_are_consistent():
    G = parallel_graph()
    model = explorer.comparison(G, 1, 3, source="synthetic fixture", terrain="fixture")
    assert model["crs"] == "EPSG:32632"
    fastest, shortest, eco = model["routes"]
    assert [r["edges"][0]["key"] for r in model["routes"]] == ["fast", "short", "eco"]
    assert fastest["edges"][0]["coordinates"] == [[10,10],[15,20],[20,10]]
    assert shortest["edges"][0]["shape"] == "node chord"
    assert eco["edges"][0]["coordinates"] == [[10,10],[15,2],[20,10]]
    assert eco["totals"]["energy_kwh"] == 1
    assert eco["edges"][0]["energy_kwh"] == -2
    for r in model["routes"]:
        expected = on.route(G, 1, 3, r["objective"])
        assert r["totals"] == {k:expected[k] for k in ("length_m","travel_time_s","energy_kwh","climb_m")}


def test_invalid_geometries_and_crs_fail_closed():
    G = parallel_graph()
    G[1][2]["eco"]["geometry"] = LineString([(0, 0), (1, 1)])
    with pytest.raises(ValueError, match="endpoints"):
        explorer.comparison(G, 1, 3, source="fixture", terrain="fixture")
    G = parallel_graph()
    G.graph["crs"] = "EPSG:4326"
    with pytest.raises(ValueError, match="projected"):
        explorer.comparison(G, 1, 3, source="fixture", terrain="fixture")


def test_html_safe_data_roundtrip():
    malicious = 'Local </script><script>alert(1)</script>& "input"'
    model = explorer.comparison(parallel_graph(), 1, 3, source=malicious, terrain="fixture")
    html = explorer.render_html(model)
    raw = re.search(r'<script id="dataset" type="application/json">(.*?)</script>', html, re.S).group(1)
    assert "</script" not in raw and malicious not in html
    assert json.loads(raw) == model


def test_zero_distance_route():
    model = explorer.comparison(parallel_graph(), 1, 1, source="fixture", terrain="fixture")
    assert all(r["edges"] == [] and not any(r["totals"].values()) for r in model["routes"])


def test_bundled_synthetic_graph_end_to_end(tmp_path):
    output = tmp_path / "routes.html"
    explorer.main(["--osm", GRID, "--route", "7.1592,62.7375", "7.1826,62.7483", "--out", str(output)])
    html = output.read_text()
    raw = re.search(r'<script id="dataset" type="application/json">(.*?)</script>', html, re.S).group(1)
    result = json.loads(raw)
    assert "synthetic fixture" in result["source"]
    assert result["terrain"] == "Flat terrain assumption (no DEM)"
    assert len(result["routes"]) == 3
    assert all(r["edges"] and r["totals"]["length_m"] > 0 for r in result["routes"])
