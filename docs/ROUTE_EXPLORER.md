# Keyed route explorer

The route explorer is a self-contained, interactive scientific diagnostic. It
compares the fastest, shortest and least-energy paths on one projected directed
road graph. It does not load map tiles, external libraries or remote data when
opened in a browser, and does not certify the roads or vehicles.

## Run offline

From the repository root:

```bash
python skills/osm-network/scripts/route_explorer.py \
  --osm data/synthetic/grid_molde.osm \
  --route 7.1592,62.7375 7.1826,62.7483 \
  --out routes.html
```

Open `routes.html` locally. The bundled road grid is synthetic, and without
`--dem` the terrain model is flat. Use a licensed, versioned OSM XML extract and
a validated projected DEM to study real infrastructure; record the input
versions and model assumptions separately.

- Toggle routes to separate overlapping geometry.
- Select an edge in the dropdown or click a visible route segment.
- Inspect directed node IDs, exact parallel-edge key, travel time, length,
  energy and climb. Reverse-oriented stored line geometry is corrected before
  drawing. Where no curve is stored, the plotted node chord is explicitly
  labelled as such.
- Compare totals computed by replaying the same keyed edges used for routing,
  not by selecting a different road between the same nodes.

## Dataflow

```mermaid
flowchart LR
    A[OSM XML or online extract] --> B[Directed projected MultiDiGraph]
    T[DEM or flat assumption] --> B
    B --> C[Edge speed time energy costs]
    C --> D[Three objective-specific solvers]
    D --> E[Exact u v key triples]
    E --> F[Replay totals and validate coordinates]
    F --> G[One strict JSON model]
    G --> H[Interactive SVG route geometry]
    G --> I[Edge inspector and objective table]
```

The JSON model is embedded in the HTML. Non-finite output, mismatched edge
totals, non-metric coordinate systems or disconnected stored geometry cause
generation to fail instead of producing a misleading visual. No full basemap
or topography is inferred. All visual routes share an equal-scale projected
coordinate system.

## Scope and limitations

This is model output, not observed transport performance. Traction models omit
acceleration, stop-start driving, HVAC, battery constraints and operating
policies. Assumed vehicle and speed coefficients need calibration. A negative
energy edge denotes modelled regeneration, not measured power generation.
Objective comparisons use the net energy on a path, not a constrained battery
state along that path. The least-energy solution is not a guarantee of a
drivable EV itinerary. Existing cached studies from before the keyed-edge and
policy baseline fixes must be regenerated before comparing results.

## Verification

`tests/test_route_explorer.py` covers unequal physical curves connecting the
same junctions, orientation correction, objective-specific totals, invalid
geometry/CRS rejection, escaped HTML payload, same-node routes and end-to-end
generation on the offline synthetic fixture. Run together with
`tests/test_osm_network.py` and `tests/test_abm.py`.
