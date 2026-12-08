"""OpenMapTiles basemap planning for the shared MapPackage.

OpenMapTiles is display infrastructure: a versioned vector-tile schema and
Planetiler profile that turns OSM into PMTiles/MBTiles for MapLibre-style
rendering. It is not a routable graph, a schedule, a DEM, or simulation
truth. This module encodes that boundary as executable checks so every
engine (computational_Logistics, offshore_simulations, NORA_BUILD_DAY)
builds and labels tiles the same way.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA_VERSION = "3.16"
ATTRIBUTION = "© OpenMapTiles © OpenStreetMap contributors"

# Canonical OpenMapTiles v3 layers (schema contract, not a wish list).
LAYERS = [
    "aerodrome_label",
    "aeroway",
    "boundary",
    "building",
    "housenumber",
    "landcover",
    "landuse",
    "mountain_peak",
    "park",
    "place",
    "poi",
    "transportation",
    "transportation_name",
    "water",
    "water_name",
    "waterway",
]

# Layers our operations/visualisation range depends on most.
CORE_LAYERS = ["water", "landcover", "landuse", "building", "transportation", "aeroway", "place"]


def _check_bbox(bbox):
    if len(bbox) != 4:
        raise ValueError("bbox_wgs84 must be [min_lon, min_lat, max_lon, max_lat]")
    min_lon, min_lat, max_lon, max_lat = (float(v) for v in bbox)
    if not (-180 <= min_lon < max_lon <= 180 and -90 <= min_lat < max_lat <= 90):
        raise ValueError(f"invalid bbox_wgs84: {bbox}")
    return [min_lon, min_lat, max_lon, max_lat]


def planetiler_command(osm_path, bbox, output, maxzoom=14, memory="3g", threads=2):
    """Exact command that builds OpenMapTiles-schema tiles for one place."""
    bbox = _check_bbox(bbox)
    if not str(output).endswith((".pmtiles", ".mbtiles")):
        raise ValueError("output must end .pmtiles or .mbtiles")
    if not 0 <= int(maxzoom) <= 16:
        raise ValueError("maxzoom must be between 0 and 16")
    bounds = ",".join(str(v) for v in bbox)
    return [
        "planetiler",
        "openmaptiles",
        f"--osm-path={osm_path}",
        f"--bounds={bounds}",
        f"--output={output}",
        "--force",
        f"--maxzoom={int(maxzoom)}",
        f"--memory={memory}",
        f"--threads={int(threads)}",
        "--storage=mmap",
    ]


def manifest_record(place, bbox, output, fetched_at, checksum=None, maxzoom=14):
    """MapPackage layer record for a basemap tile archive."""
    return {
        "role": "basemap_tiles",
        "place": place,
        "source": "OpenMapTiles schema via Planetiler from OpenStreetMap extract",
        "schema": f"openmaptiles-{SCHEMA_VERSION}",
        "format": Path(str(output)).suffix.lstrip("."),
        "path": str(output),
        "licence": "BSD-3-Clause code; CC-BY 4.0 schema cartography; ODbL OSM data",
        "attribution": ATTRIBUTION,
        "fetched_at": fetched_at,
        "crs": "EPSG:3857 tiles / EPSG:4326 bbox",
        "bbox_wgs84": _check_bbox(bbox),
        "maxzoom": int(maxzoom),
        "layers": list(LAYERS),
        "checksum": checksum,
        "authority": "presentation",
        "fallback": "OSMnx/GeoPandas figure-ground render",
        "validation": "pending",
        "not_for": ["routing", "schedules", "terrain", "simulation truth"],
    }


def validate_manifest(record):
    """Return a list of contract violations; empty means the record passes."""
    errors = []
    if record.get("role") != "basemap_tiles":
        errors.append("role must be basemap_tiles")
    if record.get("authority") != "presentation":
        errors.append("authority must stay presentation; tiles are not simulation truth")
    if record.get("format") not in ("pmtiles", "mbtiles"):
        errors.append("format must be pmtiles or mbtiles")
    attribution = record.get("attribution", "")
    if "OpenMapTiles" not in attribution or "OpenStreetMap" not in attribution:
        errors.append("attribution must credit OpenMapTiles and OpenStreetMap")
    try:
        _check_bbox(record.get("bbox_wgs84", []))
    except ValueError as exc:
        errors.append(str(exc))
    layers = record.get("layers", [])
    missing = [layer for layer in CORE_LAYERS if layer not in layers]
    if missing:
        errors.append(f"missing core layers: {', '.join(missing)}")
    unknown = [layer for layer in layers if layer not in LAYERS]
    if unknown:
        errors.append(f"unknown OpenMapTiles layers: {', '.join(unknown)}")
    if not record.get("fetched_at"):
        errors.append("fetched_at is required for provenance")
    return errors


def amber_black_style(pmtiles_url):
    """MapLibre style skeleton in the studio amber-black grammar.

    Denotation by naming: labels come from place/transportation_name/
    water_name layers; no colour legend is needed because analytical
    overlays are added as named layers above this basemap.
    """
    return {
        "version": 8,
        "name": "asthenosphere-amber-black",
        "sources": {
            "openmaptiles": {
                "type": "vector",
                "url": f"pmtiles://{pmtiles_url}",
                "attribution": ATTRIBUTION,
            }
        },
        "layers": [
            {"id": "background", "type": "background", "paint": {"background-color": "#0b0906"}},
            {"id": "water", "type": "fill", "source": "openmaptiles", "source-layer": "water",
             "paint": {"fill-color": "#12303a"}},
            {"id": "landcover", "type": "fill", "source": "openmaptiles", "source-layer": "landcover",
             "paint": {"fill-color": "#1d1710", "fill-opacity": 0.8}},
            {"id": "landuse", "type": "fill", "source": "openmaptiles", "source-layer": "landuse",
             "paint": {"fill-color": "#241a10", "fill-opacity": 0.7}},
            {"id": "aeroway", "type": "fill", "source": "openmaptiles", "source-layer": "aeroway",
             "paint": {"fill-color": "#3a2c1c"}},
            {"id": "building", "type": "fill", "source": "openmaptiles", "source-layer": "building",
             "paint": {"fill-color": "#c9a86a", "fill-opacity": 0.55, "fill-outline-color": "#e8d5a8"}},
            {"id": "transportation", "type": "line", "source": "openmaptiles",
             "source-layer": "transportation",
             "paint": {"line-color": "#e5a028", "line-width": 1.0, "line-opacity": 0.75}},
            {"id": "waterway", "type": "line", "source": "openmaptiles", "source-layer": "waterway",
             "paint": {"line-color": "#2e6b7a", "line-width": 1.0}},
            {"id": "place-label", "type": "symbol", "source": "openmaptiles", "source-layer": "place",
             "layout": {"text-field": ["get", "name"], "text-size": 12},
             "paint": {"text-color": "#f2e4c4", "text-halo-color": "#0b0906", "text-halo-width": 1.2}},
        ],
    }


def build_plan(place, bbox, osm_path, output, fetched_at):
    record = manifest_record(place, bbox, output, fetched_at)
    return {
        "place": place,
        "command": planetiler_command(osm_path, bbox, output),
        "manifest": record,
        "manifest_errors": validate_manifest(record),
        "style": amber_black_style(output),
        "join_contract": (
            "Tiles stage the map; attributed OSM/NVDB/Entur/Kartverket/EMODnet "
            "layers carry graph, schedule, terrain and depth truth."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--place", required=True)
    parser.add_argument("--bbox-wgs84", nargs=4, type=float, required=True)
    parser.add_argument("--osm-path", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--fetched-at", required=True)
    args = parser.parse_args()
    plan = build_plan(args.place, args.bbox_wgs84, args.osm_path, args.output, args.fetched_at)
    print(json.dumps(plan, indent=2))
    return 1 if plan["manifest_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
