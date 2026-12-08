---
name: openmaptiles
description: Build OpenMapTiles-schema vector basemap tiles (PMTiles/MBTiles via Planetiler) as the shared MapPackage basemap_tiles layer for computational_Logistics, offshore_simulations and NORA_BUILD_DAY, with manifest provenance, attribution and an amber-black MapLibre style. Use when a place needs automated OSM basemap, zoomable/offline maps, exploded layers or path visualisation staging.
---

# openmaptiles

OpenMapTiles solves the **automated basemap** problem: one versioned vector
tile schema (water, landcover, landuse, building, transportation, aeroway,
place, poi and kin) generated from OpenStreetMap by Planetiler into a single
PMTiles/MBTiles archive that MapLibre, GeoLibre, deck.gl or Kepler-style
front ends can render offline.

## Contract

```text
OSM extract (Geofabrik PBF) + place bbox
  -> Planetiler OpenMapTiles profile
  -> PMTiles/MBTiles basemap_tiles layer + manifest record
  -> amber-black MapLibre style
  -> analytical overlays from attributed OSM/NVDB/Entur/Kartverket/EMODnet
  -> network-science / solver / simulator / Pareto / decision card
```

Tiles are **presentation authority only**. They are generalised for display
and strip the attributes operations need, so they never replace the routable
graph, timetable, DEM, bathymetry or observed state. Rayon remains the CAD
site-context adapter; OpenMapTiles is the zoomable basemap under both.

## Engine roles

- **computational_Logistics:** urban basemap under morphology, accessibility,
  centrality, vulnerability and Pareto overlays.
- **offshore_simulations:** Worlds v2 `basemap_tiles` beside `site_context`;
  trajectories, ferry/helicopter paths and evidence frames draw over it.
- **NORA_BUILD_DAY:** precomputed offline PMTiles in L0; no live tile service
  at the table; numbers still come only from `report.json`.

## Use

```bash
python scripts/openmaptiles_plan.py \
  --place "Bergen Flesland, Norway" \
  --bbox-wgs84 5.15 60.25 5.40 60.45 \
  --osm-path norway-latest.osm.pbf \
  --output bergen-flesland.pmtiles \
  --fetched-at 2026-12-09T00:00:00Z
# then run the printed planetiler command
```

## Acceptance checks

1. Manifest role is `basemap_tiles`, authority stays `presentation`.
2. Core layers present: water, landcover, landuse, building,
   transportation, aeroway, place.
3. Attribution visible: © OpenMapTiles © OpenStreetMap contributors
   (BSD-3-Clause code, CC-BY 4.0 schema cartography, ODbL OSM data).
4. Bbox, maxzoom, fetched-at and checksum recorded in the MapPackage.
5. Terrain/depth joined separately from Kartverket/EMODnet; tiles claim no
   elevation.
6. Analytical numbers come from solver/report objects, never tile geometry.

## Limits

- Display generalisation: small features merge or drop at low zoom.
- No routing, direction, speed, capacity or schedule semantics in tiles.
- Building height only where OSM tags carry it; never invented.
- Tile generation needs Planetiler (Java 21+ or single-file launcher) plus
  water-polygon/Natural Earth sources on first run.

## Tested (`tests/test_openmaptiles.py`)

Planetiler command construction, manifest contract and rejection of
truth-claiming records, core-layer validation, amber-black style shape.
