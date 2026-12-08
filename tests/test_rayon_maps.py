import pytest

import dxf_inventory as dxf


SAMPLE = """0
SECTION
2
HEADER
9
$INSUNITS
70
6
0
ENDSEC
0
SECTION
2
ENTITIES
0
LWPOLYLINE
8
Buildings
70
1
10
0
20
0
10
10
20
0
10
10
20
20
10
0
20
20
0
LINE
8
Roads & Paths
10
-100
20
50
11
100
21
50
0
LWPOLYLINE
8
Water
70
1
10
-100
20
-50
10
100
20
-50
10
100
20
-10
10
-100
20
-10
0
POINT
8
Trees
10
25
20
25
0
ENDSEC
0
EOF
"""


def test_rayon_dxf_inventory_layers_geometry_and_scale(tmp_path):
    path = tmp_path / "molde.dxf"
    path.write_text(SAMPLE)
    inv = dxf.inventory(path, expected_area_km2=0.02)
    assert inv["feature_count"] == 4
    assert inv["canonical_layer_counts"] == {
        "buildings": 1, "roads_paths": 1, "water": 1, "trees": 1
    }
    assert inv["bbox_units"] == [-100.0, -50.0, 100.0, 50.0]
    assert inv["dimensions_units"] == [200.0, 100.0]
    assert inv["layers"]["Buildings"]["area_units2"] == pytest.approx(200.0)
    assert inv["layers"]["Roads & Paths"]["length_units"] == pytest.approx(200.0)
    assert inv["header"]["insunits"] == "6"


def test_manifest_binds_geometry_to_explicit_geography(tmp_path):
    path = tmp_path / "molde.dxf"
    path.write_text(SAMPLE)
    result = dxf.manifest(
        path,
        place="Molde, Norway",
        bbox_wgs84=[7.10, 62.72, 7.22, 62.76],
        crs="EPSG:32632",
        selected_area_km2=0.02,
    )
    assert result["place"] == "Molde, Norway"
    assert result["simulation_contract"]["graph_role"].startswith("build separately")
    assert "features" not in result["dxf"]
    assert dxf.validate_manifest(result) == {"valid": True, "errors": []}


def test_source_plan_keeps_rayon_out_of_authoritative_roles():
    plan = dxf.source_plan(["site_context", "terrain", "routable_graph"])
    assert plan["site_context"]["primary"] == "Rayon Maps DXF"
    assert "Kartverket" in plan["terrain"]["primary"]
    assert "OSM" in plan["routable_graph"]["primary"]
