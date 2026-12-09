# MapPackage architecture — Rayon, OpenMapTiles, Kartverket, OSM and the three engines

Date: 2026-12-09  
Systems: `computational_Logistics`, `offshore_simulations`, `NORA_BUILD_DAY`

## Decision

Rayon Maps is integrated as the **site-context and CAD presentation adapter**
inside a shared MapPackage layer. It is not a replacement for Kartverket,
OpenStreetMap, NVDB, Entur, EMODnet or observed operational data.

The problem it solves is specific: clean, layered, CAD-ready figure-ground for
a place — buildings, roads/paths, railways, nature, water and trees — without
first fighting GIS/CAD conversion. That makes it valuable for site analysis,
exploded views, path visualisation, simulation staging and the post engine.

The Kartverket problem is different: authoritative Norwegian terrain,
addresses, place names, N50 and related data may be unreachable from this VM
because hosts are blocked. Rayon bypasses that block only for OSM-derived site
context. It does not supply a 1 m DTM, authoritative addresses, cadastral
truth, bathymetry or a routable transport graph.

## Shared flow

```text
QUESTION / PAPER / COMPANY PROBLEM
  |
  v
MAP PACKAGE REQUEST
  place + bbox + modes + required layers + decision/simulation purpose
  |
  +--> Rayon Maps DXF -------- site context / figure-ground / CAD base
  +--> OpenMapTiles/Planetiler  basemap_tiles PMTiles/MBTiles, offline zoomable
  +--> OSM / Geofabrik ------- roads, buildings, coast, POI, graph geometry
  +--> NVDB ------------------ authoritative Norwegian road attributes
  +--> Entur ----------------- stops, routes, timetables, vehicle positions
  +--> Kartverket/Geonorge --- DTM, addresses, place names, N50
  +--> EMODnet/Kartverket ---- bathymetry/depth
  +--> User GeoJSON ---------- port layouts, sites, municipality/company data
  |
  v
MAP PACKAGE MANIFEST
  every layer: role, source, licence, fetched_at, CRS, bbox, checksum,
  authority level, fallback and validation status
  |
  v
WORLD BUILDER
  graph + land/water polygons + terrain/depth + agents/assets + schedules
  |
  v
NETWORK SCIENCE -> SOLVER -> SIMULATOR -> ENSEMBLE -> PARETO / REGRET
  |
  v
VALIDATION GATES
  provenance, extent/scale, topology, land-crossing, fitted-vs-held-out,
  report-only numbers
  |
  v
PRESENTATION / POST ENGINE
  exploded view | path visualisation | simulation film | decision card
```

## Source selection by question

| Need | Primary source | Rayon role | Fallback / note |
|---|---|---|---|
| CAD figure-ground, site context | Rayon DXF | Primary | OSMnx/GeoPandas render |
| Zoomable/offline basemap | OpenMapTiles PMTiles via Planetiler | Underlay | OSMnx/GeoPandas render |
| Building/road/water presentation layers | Rayon DXF or OSM | Fast staging | Compare counts with OSM world |
| Routable road graph | OSM/Geofabrik, NVDB attributes | None | Cached extract / Actions fetch |
| Ferry and sea legs | OSM ferry/fairway geometry + Entur | Coastal context only | Never straight-line sea legs |
| Public transport | Entur GTFS/realtime | None | Paper timetable with provenance |
| Terrain / elevation | Kartverket DTM | None | Copernicus/SRTM, labelled lower authority |
| Addresses / place names | Kartverket | Search convenience only | Gazetteer fixture, marked unverified |
| Bathymetry | Kartverket / EMODnet | Water polygon only | No depth claim without source |
| Port/company layout | User GeoJSON/CAD | Presentation base | Digitised layer with source note |
| Exploded view / poster | Validated MapPackage + renderer | Geometry ammunition | SVG/Blender/Rhino from same package |

Authority follows the question, not convenience. A beautiful Rayon layer does
not outrank an attributed graph, timetable, DTM or observed trajectory.

## Canonical MapPackage

```text
worlds/<slug>/
  world.yaml                 # committed specification
  manifest.json              # layer provenance and validation state
  basemap_tiles/
    <place>.pmtiles          # OpenMapTiles schema, generated, not committed
    style.json               # amber-black MapLibre style
  site_context/
    rayon.dxf                # fetched/exported, normally not committed
    rayon.geojson            # normalised features when needed
    rayon-report.json        # counts/metrics captured from report
  layers/
    land.geojson
    coast.geojson
    buildings.geojson
    roads.graphml
    transit.gtfs.zip
    terrain.tif
    depth.tif
  sources.yaml               # registry: licence, auth, freshness, fallback
```

Every layer record carries:

```yaml
role: basemap_tiles | site_context | graph | terrain | bathymetry | schedule | presentation
source: Rayon Maps DXF export from OpenStreetMap-derived geometry
licence: ODbL attribution required for OSM-derived data
fetched_at: 2026-12-09T00:00:00Z
crs: EPSG:32632
bbox_wgs84: [min_lon, min_lat, max_lon, max_lat]
checksum: sha256:...
authority: presentation | analytical | authoritative | observed
fallback: OSMnx/GeoPandas figure-ground
validation: pending | passed | failed
```

## Engine integration

### computational_Logistics

- **Evidence layer:** Rayon site context joins OSM/NVDB/Entur/Kartverket.
- **Analysis:** network-science morphology, centrality, accessibility and
  vulnerability run on the attributed graph, not DXF lines.
- **Decision:** pareto-plan compares interventions over scenario ensembles.
- **Story:** exploded axonometric layers, path visualisations and Rhino/
  Grasshopper data trees read the same MapPackage and report objects.

### offshore_simulations

- **Worlds v2:** add optional `site_context` beside land, coast, sealanes,
  quays, ferry, roads and GTFS.
- **Simulation:** solver, SimPy replay, trajectory contract and land-crossing
  gates remain unchanged.
- **Presentation:** Rayon buildings/roads/water/trees become the coastal/port
  figure-ground for exploded views and path films.
- **Boundary:** Rayon water is a polygon, not bathymetry; Rayon roads are
  context, not the routing graph; sea legs still follow ferry/fairway geometry.

### NORA_BUILD_DAY

- **L0 Data Tree:** precompute `worlds/<place>/site_context` before the event;
  no live Rayon dependency at the table.
- **L1/L2:** solvers and simulators consume validated graph/state layers.
- **L4 Validate:** manifest provenance and source labels enter report gates.
- **L5 Present:** Rayon-derived site context can stage a company problem,
  exploded view or path visual on the table sheet; numbers still come only
  from `report.json`.

## Kartverket failure handling

1. Try Kartverket/Geonorge from an allowed executor: GitHub Actions, laptop or
   another approved network path.
2. Cache the clipped layer with checksum, licence and fetched-at timestamp.
3. If unavailable, use Copernicus/SRTM or another labelled terrain fallback.
4. Use Rayon only to keep site-context/presentation work moving.
5. Mark every missing authoritative layer in the manifest; do not silently
   upgrade Rayon/OSM geometry into Kartverket truth.

## Acceptance gates for a Rayon layer

- Place, selected bbox, CRS, export timestamp and report URL recorded.
- DXF layer inventory matches the selected layers.
- Units and dimensions are consistent with metres and selected area.
- Extent aligns with the attributed world after CRS transformation.
- Building/road/water counts are compared with the OSM world.
- OSM attribution is present wherever the geometry is published.
- Hand edits are labelled presentation geometry until reconciled.
- Simulation numbers come from solver/report objects, never Rayon heuristics.

## First proof

Molde Røysan report `8aacqw` is the first live site-context candidate:
0.35 km², 413 buildings, 307 roads/paths, 7 nature areas, 3 water bodies and
35 trees. The remaining proof is to audit the actual exported DXF against the
existing Molde world, then render one exploded/path visual from the joined
MapPackage without changing the simulation graph.


## OpenMapTiles basemap layer

OpenMapTiles is integrated as the shared `basemap_tiles` layer: Planetiler
builds OpenMapTiles-schema PMTiles/MBTiles from the OSM extract for a place
bbox, rendered by MapLibre-style front ends in the amber-black grammar.
Canonical layers include water, landcover, landuse, building,
transportation, aeroway, place and poi.

- **computational_Logistics:** basemap under morphology, accessibility,
  centrality, vulnerability and Pareto overlays (`skills/openmaptiles`).
- **offshore_simulations:** Worlds v2 `basemap_tiles` beside `site_context`;
  trajectories and evidence frames draw over it; gates unchanged.
- **NORA_BUILD_DAY:** precomputed offline PMTiles in L0; no live tile
  service at the table; numbers still only from `report.json`.

Boundary: tiles are presentation authority. Generalisation strips routing,
schedule, capacity and terrain semantics, so attributed OSM/NVDB/Entur/
Kartverket/EMODnet layers remain the operational truth and DEM/depth join
separately. Attribution is mandatory wherever tiles render:
© OpenMapTiles © OpenStreetMap contributors (BSD-3-Clause code, CC-BY 4.0
schema cartography, ODbL OSM data). Manifest records carry schema version,
bbox, maxzoom, fetched-at and checksum; `validate_manifest()` in the
openmaptiles skill rejects any record claiming more than presentation
authority.

OpenMapTiles proof, 2026-12-09: Bergen/Flesland bbox
[5.15, 60.25, 5.40, 60.45] clipped from the Norway OSM extract
(1,513,899 nodes in bbox, 177,998 ways, 12 MB PBF), Planetiler
OpenMapTiles profile built `bergen-flesland.pmtiles` in 57 s:
7.5 MB, 340 tiles, schema 3.16.0, all 16 canonical layers present
including aeroway, building, transportation and water.
SHA256 232771ba92945bf2e596c4ceb4a94a5e05c7fa994f01f732afd87a6432f00f0e.
Tile archive is a generated artefact and is not committed.
