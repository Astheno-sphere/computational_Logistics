---
name: rayon-maps
description: Turn a Rayon Maps DXF site export into an audited map package for simulation and presentation, with layer inventory, geometry normalisation, scale/extent checks and an explicit join contract to attributed OSM, Entur and Kartverket graph data. Use when Rayon supplies the CAD figure-ground or site-plan base for Molde, offshore, NORA or computational-logistics work.
---

# rayon-maps

Rayon Maps solves the **CAD-ready site base** problem: select an area, choose
buildings, roads/paths, green areas, water and trees, then export layered DXF
and a site report. It does not by itself solve routing or simulation.

## Contract

```text
Rayon area + layers
  -> DXF figure-ground / site geometry
  -> dxf_inventory.py layer, scale and extent audit
  -> map manifest (place, WGS84 bbox, CRS, export time, attribution)
  -> attributed OSM / Entur / Kartverket graph and state data
  -> network-science + pareto-plan + solver/simulator
  -> validated SVG/PNG/video or Rhino/Rayon presentation edit
```

The DXF is geometry and presentation context. The simulation graph must retain
source IDs, tags, direction, speeds, schedules, capacities and provenance from
its attributed data source. Never infer a routable network from DXF lines
alone.

In the shared architecture this is the MapPackage `site_context` layer:
computational_Logistics uses it for morphology/story, offshore adds it as an
optional Worlds v2 presentation layer, and NORA precomputes it in L0 for
offline table use. Kartverket remains primary for DTM, addresses and place
names; when its hosts are blocked, fetch/cache through an allowed executor or
use a labelled DEM fallback. Rayon keeps site-context work moving, but never
upgrades OSM-derived geometry into Kartverket truth. The executable
`source_plan()` and `validate_manifest()` functions encode that boundary.

## Use

```bash
python scripts/dxf_inventory.py --dxf molde.dxf
python scripts/dxf_inventory.py --dxf molde.dxf \
  --place "Molde, Norway" \
  --bbox-wgs84 7.10 62.72 7.22 62.76 \
  --crs EPSG:32632 \
  --selected-area-km2 6.5 \
  --features-out molde-rayon.geojson
```

The bbox above is an example shape only; record the actual selected extent for
every export.

## Acceptance checks

1. Expected canonical layers are present: buildings, roads/paths, green,
   water and trees where selected.
2. DXF dimensions are consistent with metres and the selected area.
3. DXF extent aligns with the recorded WGS84 bbox after CRS transformation.
4. Building, road and water counts are compared with the source graph/world.
5. OpenStreetMap attribution and export timestamp are stored in the manifest.
6. Any hand edit in Rayon/Rhino is labelled presentation geometry until it is
   reconciled with the attributed source.

## Limits

- ASCII DXF only in the local parser; binary DXF/DWG needs conversion first.
- Supported entities: LINE, LWPOLYLINE, POLYLINE/VERTEX, POINT, CIRCLE, ARC,
  TEXT and MTEXT.
- CRS and georeference are manifest facts, not inferred from DXF geometry.
- Rayon site metrics are useful diagnostics, not substitutes for network
  accessibility, solver feasibility or observed demand.

## Tested (`tests/test_rayon_maps.py`)

Synthetic layered DXF with building/water polygons, a road line and a tree
point: layer canonicalisation, bbox/dimensions, area/length inventory and
manifest contract.
