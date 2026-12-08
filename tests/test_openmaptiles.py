import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "openmaptiles" / "scripts" / "openmaptiles_plan.py"
spec = importlib.util.spec_from_file_location("openmaptiles_plan", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

BBOX = [5.15, 60.25, 5.40, 60.45]


def test_planetiler_command_is_exact():
    cmd = mod.planetiler_command("norway.osm.pbf", BBOX, "bergen.pmtiles")
    assert cmd[:2] == ["planetiler", "openmaptiles"]
    assert "--bounds=5.15,60.25,5.4,60.45" in cmd
    assert "--output=bergen.pmtiles" in cmd


def test_manifest_passes_contract():
    record = mod.manifest_record("Bergen Flesland", BBOX, "bergen.pmtiles", "2026-12-09T00:00:00Z")
    assert mod.validate_manifest(record) == []
    assert record["authority"] == "presentation"
    assert "routing" in record["not_for"]


def test_truth_claiming_record_is_rejected():
    record = mod.manifest_record("Molde", [7.05, 62.68, 7.30, 62.80], "molde.pmtiles", "2026-12-09T00:00:00Z")
    record["authority"] = "authoritative"
    record["attribution"] = ""
    errors = mod.validate_manifest(record)
    assert any("presentation" in e for e in errors)
    assert any("attribution" in e for e in errors)


def test_missing_core_layer_is_rejected():
    record = mod.manifest_record("Molde", [7.05, 62.68, 7.30, 62.80], "molde.pmtiles", "2026-12-09T00:00:00Z")
    record["layers"] = [layer for layer in record["layers"] if layer != "aeroway"]
    assert any("aeroway" in e for e in mod.validate_manifest(record))


def test_style_is_amber_black_with_named_layers():
    style = mod.amber_black_style("bergen.pmtiles")
    ids = [layer["id"] for layer in style["layers"]]
    assert ids[0] == "background"
    assert {"water", "building", "transportation", "aeroway", "place-label"} <= set(ids)
    assert "OpenMapTiles" in style["sources"]["openmaptiles"]["attribution"]
