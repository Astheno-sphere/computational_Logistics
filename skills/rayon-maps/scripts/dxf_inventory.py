#!/usr/bin/env python3
"""Inventory and normalise a Rayon Maps DXF export.

Rayon Maps is treated as a CAD/site-plan front end, not as the simulation
source of truth.  This dependency-light ASCII DXF reader extracts the layer
inventory, geometry, bounding box and scale evidence needed to build a
canonical map package.  The routable graph still comes from OSM/Entur/
Kartverket or another attributed source, because DXF geometry normally loses
OSM IDs, tags, direction, speeds and schedules.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


LAYER_ALIASES = {
    "buildings": ("building", "buildings", "footprint", "built"),
    "roads_paths": ("road", "roads", "street", "path", "paths", "highway"),
    "green": ("green", "park", "forest", "nature", "vegetation", "grass"),
    "water": ("water", "river", "lake", "sea", "coast", "hydro"),
    "trees": ("tree", "trees"),
}


def _pairs(text):
    lines = text.splitlines()
    pairs = []
    for i in range(0, len(lines) - 1, 2):
        try:
            code = int(lines[i].strip())
        except ValueError:
            continue
        pairs.append((code, lines[i + 1].strip()))
    return pairs


def _floats(entity, code):
    return [float(v) for c, v in entity if c == code]


def _first(entity, code, default=None):
    for c, v in entity:
        if c == code:
            return v
    return default


def _points(entity):
    xs, ys = _floats(entity, 10), _floats(entity, 20)
    return [[x, y] for x, y in zip(xs, ys)]


def _length(points, closed=False):
    pairs = list(zip(points, points[1:]))
    if closed and len(points) > 2:
        pairs.append((points[-1], points[0]))
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in pairs)


def _area(points):
    if len(points) < 3:
        return 0.0
    return abs(sum(
        a[0] * b[1] - b[0] * a[1]
        for a, b in zip(points, points[1:] + points[:1])
    )) / 2.0


def _feature(entity_type, layer, geometry, properties=None):
    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {
            "source": "rayon-maps-dxf",
            "dxf_entity": entity_type,
            "dxf_layer": layer,
            **(properties or {}),
        },
    }


def _entity_feature(entity_type, entity):
    layer = _first(entity, 8, "0")
    if entity_type == "LINE":
        points = _points(entity)
        end = [_floats(entity, 11), _floats(entity, 21)]
        if points and end[0] and end[1]:
            points.append([end[0][0], end[1][0]])
        if len(points) == 2:
            return _feature(entity_type, layer,
                            {"type": "LineString", "coordinates": points},
                            {"length_units": _length(points)})
    elif entity_type in {"LWPOLYLINE", "POLYLINE"}:
        points = _points(entity)
        flags = int(float(_first(entity, 70, "0") or 0))
        closed = bool(flags & 1)
        if closed and len(points) >= 3:
            ring = points if points[0] == points[-1] else points + [points[0]]
            return _feature(entity_type, layer,
                            {"type": "Polygon", "coordinates": [ring]},
                            {"area_units2": _area(points),
                             "perimeter_units": _length(points, closed=True)})
        if len(points) >= 2:
            return _feature(entity_type, layer,
                            {"type": "LineString", "coordinates": points},
                            {"length_units": _length(points)})
    elif entity_type == "POINT":
        points = _points(entity)
        if points:
            return _feature(entity_type, layer,
                            {"type": "Point", "coordinates": points[0]})
    elif entity_type == "CIRCLE":
        points = _points(entity)
        radius = float(_first(entity, 40, "0") or 0)
        if points and radius > 0:
            cx, cy = points[0]
            ring = [[cx + radius * math.cos(2 * math.pi * i / 64),
                     cy + radius * math.sin(2 * math.pi * i / 64)]
                    for i in range(65)]
            return _feature(entity_type, layer,
                            {"type": "Polygon", "coordinates": [ring]},
                            {"radius_units": radius,
                             "area_units2": math.pi * radius * radius})
    elif entity_type == "ARC":
        points = _points(entity)
        radius = float(_first(entity, 40, "0") or 0)
        start = math.radians(float(_first(entity, 50, "0") or 0))
        end = math.radians(float(_first(entity, 51, "0") or 0))
        if points and radius > 0:
            if end < start:
                end += 2 * math.pi
            cx, cy = points[0]
            arc = [[cx + radius * math.cos(start + (end - start) * i / 32),
                    cy + radius * math.sin(start + (end - start) * i / 32)]
                   for i in range(33)]
            return _feature(entity_type, layer,
                            {"type": "LineString", "coordinates": arc},
                            {"length_units": _length(arc), "radius_units": radius})
    elif entity_type in {"TEXT", "MTEXT"}:
        points = _points(entity)
        if points:
            return _feature(entity_type, layer,
                            {"type": "Point", "coordinates": points[0]},
                            {"text": _first(entity, 1, "")})
    return None


def parse_dxf(path):
    """Parse supported ASCII DXF entities into GeoJSON-like features."""
    text = Path(path).read_text(errors="ignore")
    if "\x00" in text[:4096]:
        raise ValueError("binary DXF is not supported; export ASCII DXF")
    pairs = _pairs(text)
    features = []
    entity_counts = Counter()
    section = None
    current_type = None
    current = []
    polyline = None
    polyline_vertices = []

    def flush():
        nonlocal current_type, current
        if section == "ENTITIES" and current_type:
            entity_counts[current_type] += 1
            feature = _entity_feature(current_type, current)
            if feature:
                features.append(feature)
        current_type, current = None, []

    i = 0
    while i < len(pairs):
        code, value = pairs[i]
        if code == 0 and value == "SECTION":
            flush()
            section = pairs[i + 1][1] if i + 1 < len(pairs) and pairs[i + 1][0] == 2 else None
            i += 2
            continue
        if code == 0 and value == "ENDSEC":
            flush()
            section = None
            i += 1
            continue
        if section == "ENTITIES" and code == 0:
            if value == "POLYLINE":
                flush()
                polyline = []
                polyline_vertices = []
                current_type, current = "POLYLINE_HEADER", []
            elif value == "VERTEX" and polyline is not None:
                current_type, current = "VERTEX", []
            elif value == "SEQEND" and polyline is not None:
                entity_counts["POLYLINE"] += 1
                entity = polyline + [
                    pair for vertex in polyline_vertices for pair in vertex
                ]
                feature = _entity_feature("POLYLINE", entity)
                if feature:
                    features.append(feature)
                polyline, polyline_vertices = None, []
                current_type, current = None, []
            else:
                if current_type == "VERTEX" and polyline is not None:
                    polyline_vertices.append(current)
                elif current_type == "POLYLINE_HEADER" and polyline is not None:
                    polyline = current
                else:
                    flush()
                current_type, current = value, []
            i += 1
            continue
        if section == "ENTITIES" and current_type:
            current.append((code, value))
        i += 1
    flush()
    return {"features": features, "entity_counts": dict(entity_counts),
            "header": _header(pairs)}


def _header(pairs):
    header = {}
    for i, (code, value) in enumerate(pairs[:-1]):
        if code == 9 and value in {"$INSUNITS", "$MEASUREMENT"}:
            header[value[1:].lower()] = pairs[i + 1][1]
    return header


def _all_points(features):
    points = []
    for feature in features:
        geometry = feature["geometry"]
        coords = geometry["coordinates"]
        if geometry["type"] == "Point":
            points.append(coords)
        elif geometry["type"] == "LineString":
            points.extend(coords)
        elif geometry["type"] == "Polygon":
            for ring in coords:
                points.extend(ring)
    return points


def canonical_layer(layer):
    normalised = re.sub(r"[^a-z0-9]+", "_", layer.lower()).strip("_")
    for canonical, aliases in LAYER_ALIASES.items():
        if any(alias in normalised for alias in aliases):
            return canonical
    return "other"


def inventory(path, expected_area_km2=None):
    parsed = parse_dxf(path)
    features = parsed["features"]
    points = _all_points(features)
    bbox = None
    dimensions = None
    if points:
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        bbox = [min(xs), min(ys), max(xs), max(ys)]
        dimensions = [bbox[2] - bbox[0], bbox[3] - bbox[1]]

    layers = defaultdict(lambda: {
        "features": 0, "geometry_types": Counter(),
        "length_units": 0.0, "area_units2": 0.0,
    })
    canonical = Counter()
    for feature in features:
        layer = feature["properties"]["dxf_layer"]
        stats = layers[layer]
        stats["features"] += 1
        stats["geometry_types"][feature["geometry"]["type"]] += 1
        stats["length_units"] += feature["properties"].get(
            "length_units", feature["properties"].get("perimeter_units", 0.0)
        )
        stats["area_units2"] += feature["properties"].get("area_units2", 0.0)
        canonical[canonical_layer(layer)] += 1

    warnings = []
    if not features:
        warnings.append("no supported DXF entities found")
    if bbox and max(dimensions) < 10:
        warnings.append("bounding box is under 10 units; check whether units are metres")
    if expected_area_km2 and dimensions:
        bbox_area_km2 = dimensions[0] * dimensions[1] / 1e6
        if bbox_area_km2 > expected_area_km2 * 4:
            warnings.append(
                "bounding-box area is over 4x the expected selected area; check units/origin"
            )
    warnings.append(
        "DXF geometry is not a routable graph: join it to attributed OSM/Entur/Kartverket data"
    )
    warnings.append(
        "CRS/georeference must be recorded in the map manifest; do not infer it from DXF alone"
    )
    return {
        "source": str(path),
        "header": parsed["header"],
        "entity_counts": parsed["entity_counts"],
        "feature_count": len(features),
        "bbox_units": bbox,
        "dimensions_units": dimensions,
        "layers": {
            layer: {**stats, "geometry_types": dict(stats["geometry_types"])}
            for layer, stats in sorted(layers.items())
        },
        "canonical_layer_counts": dict(canonical),
        "warnings": warnings,
        "features": features,
    }


def manifest(path, place, bbox_wgs84, crs, selected_area_km2=None,
             source_url="https://maps.rayon.design/app"):
    """Map-package manifest binding Rayon geometry to an explicit geography."""
    inv = inventory(path, expected_area_km2=selected_area_km2)
    return {
        "place": place,
        "source": "Rayon Maps DXF export from OpenStreetMap-derived geometry",
        "source_url": source_url,
        "bbox_wgs84": bbox_wgs84,
        "crs": crs,
        "selected_area_km2": selected_area_km2,
        "dxf": {k: v for k, v in inv.items() if k != "features"},
        "simulation_contract": {
            "geometry_role": "CAD figure-ground, massing context and presentation base",
            "graph_role": "build separately from attributed OSM/Entur/Kartverket data",
            "join_keys": ["bbox_wgs84", "crs", "place", "export timestamp"],
            "required_checks": [
                "layer inventory", "unit/scale check", "extent alignment",
                "building/road/water count comparison", "OSM attribution",
            ],
        },
    }


SOURCE_PLAN = {
    "site_context": {
        "primary": "Rayon Maps DXF",
        "role": "CAD figure-ground and presentation base",
        "fallback": "OSMnx/GeoPandas figure-ground",
        "authority": "presentation",
    },
    "routable_graph": {
        "primary": "OSM/Geofabrik with NVDB attributes where available",
        "role": "directed graph with tags, direction and costs",
        "fallback": "cached extract fetched by an allowed executor",
        "authority": "analytical",
    },
    "public_transport": {
        "primary": "Entur GTFS/realtime",
        "role": "stops, routes, timetables and observed vehicles",
        "fallback": "paper timetable with per-value provenance",
        "authority": "authoritative",
    },
    "terrain": {
        "primary": "Kartverket DTM via Geonorge",
        "role": "elevation and grade",
        "fallback": "Copernicus/SRTM DEM, labelled lower authority",
        "authority": "authoritative",
    },
    "addresses_places": {
        "primary": "Kartverket addresses and place names",
        "role": "authoritative Norwegian names and addresses",
        "fallback": "gazetteer fixture marked unverified",
        "authority": "authoritative",
    },
    "bathymetry": {
        "primary": "Kartverket/EMODnet depth",
        "role": "water depth and navigability evidence",
        "fallback": "no depth claim",
        "authority": "authoritative",
    },
    "presentation": {
        "primary": "validated MapPackage renderer",
        "role": "exploded view, path visualisation and post visual",
        "fallback": "SVG/Blender/Rhino from the same package",
        "authority": "presentation",
    },
}


def source_plan(needs):
    """Return the source contract for each requested MapPackage need."""
    unknown = [need for need in needs if need not in SOURCE_PLAN]
    if unknown:
        raise KeyError(f"unknown MapPackage needs: {unknown!r}")
    return {need: dict(SOURCE_PLAN[need]) for need in needs}


def validate_manifest(data):
    """Validate the minimum shared MapPackage manifest contract."""
    errors = []
    for field in ("place", "source", "source_url", "bbox_wgs84", "crs",
                  "simulation_contract"):
        if not data.get(field):
            errors.append(f"missing {field}")
    bbox = data.get("bbox_wgs84") or []
    if len(bbox) != 4:
        errors.append("bbox_wgs84 must contain four numbers")
    elif not (-180 <= bbox[0] < bbox[2] <= 180 and -90 <= bbox[1] < bbox[3] <= 90):
        errors.append("bbox_wgs84 must be ordered min_lon,min_lat,max_lon,max_lat")
    contract = data.get("simulation_contract") or {}
    for field in ("geometry_role", "graph_role", "join_keys", "required_checks"):
        if not contract.get(field):
            errors.append(f"missing simulation_contract.{field}")
    return {"valid": not errors, "errors": errors}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dxf", required=True)
    parser.add_argument("--place")
    parser.add_argument("--bbox-wgs84", nargs=4, type=float,
                        metavar=("MIN_LON", "MIN_LAT", "MAX_LON", "MAX_LAT"))
    parser.add_argument("--crs")
    parser.add_argument("--selected-area-km2", type=float)
    parser.add_argument("--features-out", help="write GeoJSON-like features here")
    args = parser.parse_args(argv)
    inv = inventory(args.dxf, expected_area_km2=args.selected_area_km2)
    if args.features_out:
        Path(args.features_out).write_text(json.dumps({
            "type": "FeatureCollection", "features": inv["features"]
        }, indent=1))
    if args.place or args.bbox_wgs84 or args.crs:
        if not (args.place and args.bbox_wgs84 and args.crs):
            parser.error("--place, --bbox-wgs84 and --crs must be supplied together")
        result = manifest(
            args.dxf, args.place, args.bbox_wgs84, args.crs,
            selected_area_km2=args.selected_area_km2,
        )
    else:
        result = {k: v for k, v in inv.items() if k != "features"}
    json.dump(result, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
