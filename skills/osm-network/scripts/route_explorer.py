#!/usr/bin/env python3
"""Build a self-contained, offline comparison of three routing objectives.

The explorer is a research diagnostic: it replays the exact keyed graph edges
and does not estimate operational cost or traffic. No tiles, JavaScript
dependencies, network requests, or geocoding are needed when opening the HTML.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import osm_network as on

OBJECTIVES = ("travel_time", "length", "energy_kwh")


def _point(G, node):
    point = [float(G.nodes[node][axis]) for axis in ("x", "y")]
    if not all(map(math.isfinite, point)):
        raise ValueError("non-finite node coordinate")
    return point


def _geometry(G, u, v, key):
    """Select the actual edge geometry, oriented from u to v; do not invent curves."""
    edge = G[u][v][key]
    start, end = _point(G, u), _point(G, v)
    line = edge.get("geometry")
    if line is None:
        return [start, end], "node chord"
    if getattr(line, "geom_type", None) != "LineString" or line.is_empty:
        raise ValueError("edge geometry must be a nonempty LineString")
    coords = [[float(p[0]), float(p[1])] for p in line.coords]
    if len(coords) < 2 or not all(math.isfinite(x) for p in coords for x in p):
        raise ValueError("invalid edge geometry")
    forward = math.dist(coords[0], start) + math.dist(coords[-1], end)
    reverse = math.dist(coords[-1], start) + math.dist(coords[0], end)
    if reverse < forward:
        coords.reverse()
    # OSMnx graphs are projected to metres by build(); refuse disconnected curves.
    if max(math.dist(coords[0], start), math.dist(coords[-1], end)) > 1.0:
        raise ValueError("edge geometry does not connect its graph endpoints within 1 m")
    return coords, "edge geometry"


def _edge(G, u, v, k):
    d = G[u][v][k]
    coords, shape = _geometry(G, u, v, k)
    return {
        "from": str(u), "to": str(v), "key": str(k),
        "key_type": type(k).__name__,
        "length_m": float(d["length"]),
        "travel_time_s": float(d["travel_time"]),
        "energy_kwh": float(d["energy_kwh"]),
        "climb_m": max(0.0, float(G.nodes[v]["elevation"]) - float(G.nodes[u]["elevation"])),
        "coordinates": coords, "shape": shape,
    }


def comparison(G, origin, destination, *, source, terrain):
    """One data model for the map, comparison table and edge-level inspector."""
    from pyproj import CRS

    crs = CRS.from_user_input(G.graph["crs"])
    if not crs.is_projected or any(abs(axis.unit_conversion_factor - 1.0) > 1e-12 for axis in crs.axis_info[:2]):
        raise ValueError("route explorer requires projected coordinates in metres")
    if not str(source).strip() or not str(terrain).strip():
        raise ValueError("source and terrain descriptions are required")
    routes = []
    for weight in OBJECTIVES:
        result = on.route(G, origin, destination, weight)
        # Replay the precise keyed result independently of display and verify metrics.
        totals = on.route_totals(G, result["nodes"], edges=result["edges"])
        for name, value in totals.items():
            if not math.isfinite(value) or result[name] != value:
                raise ValueError(f"route replay mismatch: {name}")
        edges = [_edge(G, u, v, k) for u, v, k in result["edges"]]
        for name in totals:
            edge_sum = sum(edge[name] for edge in edges)
            if round(edge_sum, 6 if name == "energy_kwh" else 3) != totals[name]:
                raise ValueError(f"display edge total mismatch: {name}")
        routes.append({"objective": weight, "totals": totals, "edges": edges})
    payload = {
        "schema_version": 1, "source": str(source), "terrain": str(terrain),
        "claim_scope": "research diagnostic, not operational validation",
        "crs": crs.to_string(),
        "origin": {"node": str(origin), "coordinates": _point(G, origin)},
        "destination": {"node": str(destination), "coordinates": _point(G, destination)},
        "routes": routes,
    }
    # Strict serialisation rejects NaN/infinity anywhere, including geometry.
    json.dumps(payload, allow_nan=False)
    return payload


def render_html(payload):
    """Embed only the verified comparison model; data cannot escape the script element."""
    data = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return _HTML.replace("/*__ROUTES__*/", data, 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--osm", help="local OSM XML")
    source.add_argument("--place", help="online OSM place download")
    parser.add_argument("--dem", help="DEM GeoTIFF; otherwise assumes flat terrain")
    parser.add_argument("--route", required=True, nargs=2, metavar="LON,LAT")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    graph = on.build(osm=args.osm, place=args.place, dem=args.dem)
    origin, destination = [on.nearest(graph, *map(float, point.split(","))) for point in args.route]
    if args.osm:
        source_label = f"Local OSM XML: {Path(args.osm).name}"
        if "synthetic" in Path(args.osm).parts or Path(args.osm).name == "grid_molde.osm":
            source_label += " (synthetic fixture, not actual streets)"
    else:
        source_label = f"Online OSM download: {args.place}; review extract and attribution"
    terrain = f"DEM input: {Path(args.dem).name}; review accuracy" if args.dem else "Flat terrain assumption (no DEM)"
    payload = comparison(graph, origin, destination, source=source_label, terrain=terrain)
    args.out.write_text(render_html(payload), encoding="utf-8")
    print(json.dumps({"html": str(args.out), "routes": [r["totals"] for r in payload["routes"]]}, allow_nan=False))


_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Route objective explorer · Asthenosphere</title>
<style>
:root{color-scheme:dark;--bg:#111e25;--panel:#172a33;--text:#eaf1ef;--muted:#afc1c4;--line:#334b54}
*{box-sizing:border-box}body{background:var(--bg);color:var(--text);margin:0;font:15px/1.5 system-ui,sans-serif}
main{max-width:1450px;margin:auto;padding:clamp(16px,3vw,44px)}h1{font-size:clamp(25px,4vw,40px);line-height:1.17;margin:0 0 8px}h2{font-size:18px;margin:0 0 14px}
p{margin:6px 0;color:var(--muted)}.grid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:16px;margin-top:20px}
section{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px;min-width:0}
.controls{display:flex;flex-wrap:wrap;gap:10px 18px;margin-bottom:10px}label{display:flex;gap:6px;align-items:center;cursor:pointer}
svg{display:block;width:100%;aspect-ratio:1.65;background:#101b23;border:1px solid var(--line);border-radius:8px}
path{fill:none;stroke-width:3.5;stroke-linecap:round;stroke-linejoin:round;cursor:pointer}
path:hover,path:focus{stroke-width:7;outline:none}.source{font-size:13px}small{display:block;color:var(--muted)}
.table{overflow:auto;margin-top:16px}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:10px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-weight:500}
select{width:100%;padding:10px;border-radius:6px;border:1px solid #63777c;background:#101b23;color:var(--text);margin:10px 0}
dl{display:grid;grid-template-columns:1fr 1fr;gap:6px 12px;margin:10px 0}dt{color:var(--muted)}dd{margin:0;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.notice{border-left:3px solid #ecb875;padding-left:12px;margin-top:16px}footer{margin-top:15px;font-size:12px;color:var(--muted)}
@media(max-width:850px){.grid{grid-template-columns:1fr}}
</style></head><body><main>
<header><h1>Route objective explorer</h1><p>Compare the concrete directed edges chosen by fastest, shortest and least-energy routing.</p>
<p class="source" id="source"></p><p class="source" id="terrain"></p><p class="notice">Research diagnostic only. Traction energy excludes stop-start operation, HVAC and battery limits. Speeds and vehicle parameters may be assumptions. This is not operational validation.</p></header>
<div class="grid"><section><h2>Projected route geometry</h2><div id="controls" class="controls"></div>
<svg id="map" viewBox="0 0 800 480" role="img" aria-label="Projected routes with physical edge geometry"></svg>
<small id="scale"></small><small>Only solved route geometry is shown. Overlap is possible; use toggles or the edge inspector.</small></section>
<section><h2>Edge inspector</h2><p>Select an exact directed edge; compare modelled cost with its route total.</p>
<label for="edges">Route and edge</label><select id="edges"></select><dl id="detail"></dl><p id="shape"></p></section></div>
<section class="table"><h2>Objective comparison</h2><table><thead><tr><th>Objective</th><th>Distance (m)</th><th>Time (s)</th><th>Energy (kWh)</th><th>Climb (m)</th><th>Edges</th></tr></thead><tbody id="totals"></tbody></table>
<small>Numbers replayed from the same edge keys used by the path solver. Negative energy represents modelled regeneration; it is not measured.</small></section>
<footer>Asthenosphere · Offline research output. OSM-derived input, if applicable: © OpenStreetMap contributors.</footer>
</main><script id="dataset" type="application/json">/*__ROUTES__*/</script><script>
'use strict';
const D=JSON.parse(document.getElementById('dataset').textContent);
const names={travel_time:'Fastest',length:'Shortest',energy_kwh:'Least energy'};
const colors={travel_time:'#5bd5e0',length:'#ffd27d',energy_kwh:'#de98ff'};
const fmt=(v,d=3)=>Number(v).toLocaleString('en',{maximumFractionDigits:d});
document.getElementById('source').textContent='Source: '+D.source;
document.getElementById('terrain').textContent='Terrain: '+D.terrain;
const svg=document.getElementById('map'), select=document.getElementById('edges'), details=document.getElementById('detail');
const all=[D.origin.coordinates,D.destination.coordinates,...D.routes.flatMap(r=>r.edges.flatMap(e=>e.coordinates))];
let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;for(const p of all){minX=Math.min(minX,p[0]);maxX=Math.max(maxX,p[0]);minY=Math.min(minY,p[1]);maxY=Math.max(maxY,p[1]);}
const spanX=maxX-minX,spanY=maxY-minY,scale=Math.min(700/Math.max(spanX,1),380/Math.max(spanY,1));
const proj=p=>[400+(p[0]-(minX+maxX)/2)*scale,240-(p[1]-(minY+maxY)/2)*scale];
document.getElementById('scale').textContent=D.crs+' · '+fmt(100/scale,1)+' m per 100 SVG units · grid north up';
const ns='http://www.w3.org/2000/svg';
const el=(tag,attr)=>{const e=document.createElementNS(ns,tag);Object.entries(attr).forEach(([k,v])=>e.setAttribute(k,v));return e};
const options=[];
for(const r of D.routes){
 const label=document.createElement('label'),input=document.createElement('input');input.type='checkbox';input.checked=true;input.setAttribute('aria-label',names[r.objective]+' route');input.style.accentColor=colors[r.objective];label.append(input,document.createTextNode(names[r.objective]));document.getElementById('controls').append(label);
 const group=el('g',{'data-objective':r.objective});svg.append(group);input.addEventListener('change',()=>{group.style.display=input.checked?'':'none'});
 const tr=document.createElement('tr');[names[r.objective],fmt(r.totals.length_m),fmt(r.totals.travel_time_s),fmt(r.totals.energy_kwh,6),fmt(r.totals.climb_m),r.edges.length].forEach((val,i)=>{const td=document.createElement('td');td.textContent=val;if(i===0)td.style.color=colors[r.objective];tr.append(td)});document.getElementById('totals').append(tr);
 r.edges.forEach((e,i)=>{
   const id=String(options.length);options.push({r,e,i});
   const opt=document.createElement('option');opt.value=id;opt.textContent=names[r.objective]+' · '+(i+1)+' · '+e.from+' → '+e.to+' ['+e.key+']';select.append(opt);
   const d=e.coordinates.map((p,j)=>(j?'L':'M')+proj(p).join(' ')).join(' ');
   const path=el('path',{d,stroke:colors[r.objective],tabindex:'0',role:'button','aria-label':opt.textContent});
   path.addEventListener('click',()=>{select.value=id;inspect()});path.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();select.value=id;inspect()}});
   const title=el('title',{});title.textContent=opt.textContent;path.append(title);group.append(path);
 });
}
for(const [p,label] of [[D.origin,'O'],[D.destination,'D']]){
 const [x,y]=proj(p.coordinates),circle=el('circle',{cx:x,cy:y,r:8,fill:'#eaf1ef',stroke:'#172a33','stroke-width':2});svg.append(circle);
 const txt=el('text',{x:x+12,y:y-10,fill:'#eaf1ef','font-size':14});txt.textContent=label+' · '+p.node;svg.append(txt);
}
function inspect(){details.replaceChildren();const entry=options[Number(select.value)];if(!entry){document.getElementById('shape').textContent='Origin and destination resolve to the same node; no edges traversed.';return}
 const {r,e,i}=entry;[['Objective',names[r.objective]],['Sequence',i+1],['From → to',e.from+' → '+e.to],['Edge key',e.key+' ('+e.key_type+')'],['Length',fmt(e.length_m)+' m'],['Travel time',fmt(e.travel_time_s)+' s'],['Energy',fmt(e.energy_kwh,6)+' kWh'],['Climb',fmt(e.climb_m)+' m']].forEach(([k,v])=>{const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=v;details.append(dt,dd)});
 document.getElementById('shape').textContent=e.shape==='node chord'?'No stored edge curve; the map displays the straight node chord, not a measured road shape.':'Stored edge geometry, oriented from the origin node to the destination node.';
}
select.addEventListener('change',inspect);inspect();
</script></body></html>
"""


if __name__ == "__main__":
    main()
