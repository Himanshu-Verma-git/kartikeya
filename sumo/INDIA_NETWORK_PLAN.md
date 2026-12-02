# Plan: Acquire & Adapt an Indian-City SUMO Network

## Goal
Obtain a pre-configured SUMO network for an Indian city/region, then modify it to match the architectural decisions (edge-level control, SUMO edge semantics, lane-changing freedom, no buses, practical Indian traffic).

## Phase A — Source a network (no pre-made Indian city net.xml found)

The web research shows there is **no ready-made Indian-city `net.xml`** in public SUMO repos. The reliable approach is:
1. Download an OpenStreetMap (OSM) extract for an Indian city/region (Mumbai, Delhi, Bangalore, or a smaller dense urban core).
2. Convert OSM → SUMO `net.xml` using `netconvert` with flags tuned for Indian urban roads (traffic lights, junction joining, edge names preserved).
3. Generate trips/routes with `randomTrips.py` or flow-based demand.
4. Patch the network with a Python script (remove buses, allow lane-changing freedom, align edges/connections/nodes with `network.yaml`).

## Phase B — Network modification requirements (from architecture decisions)

| Requirement | How to implement |
|-------------|------------------|
| Edge-level control | Treat each SUMO edge as one controlled approach (one direction). Keep `--output.original-names` so edge IDs are traceable. |
| Lane-changing freedom | Remove `allow` / `disallow` lane restrictions per vehicle class; ensure all passenger vehicle classes can use all lanes on an edge. Set `laneChangeMode` permissive via `vType` or route files. |
| Remove buses | Filter out `bus` / `coach` vTypes from `.rou.xml` / `.add.xml`; add `--remove-edges.by-vclass bus` equivalent if any bus-only edges exist. |
| Indian road/traffic | Adjust edge types (arterial vs local), lane counts (typically 2–4 per direction in Indian cities), speed limits (20–40 km/h urban), and vehicle mix (2-wheelers, cars, auto-rickshaws, no buses). |
| Traffic signals | Use `--tls.guess-signals --tls.join --try-join-tls` in netconvert so intersections get TLS programs. |
| Connections/Nodes | Preserve SUMO connections (`con.xml`) so conflict matrix can be derived per node. |

## Phase C — Deliverables (subsequent pieces)

1. `scripts/download_osm_india.py` — helper to fetch OSM bbox for a chosen Indian city.
2. `scripts/build_india_net.sh` — netconvert command with Indian-tuned flags.
3. `scripts/generate_trips.py` — trip generation excluding buses.
4. `scripts/patch_network.py` — post-process `net.xml` + `rou.xml`: remove buses, lane freedom, edge/type tuning.

## Chosen city (placeholder)

Default: **Mumbai — Kala Ghoda / Fort area** (dense urban, signalized intersections, matches the GitHub example referenced in research). Change the bbox in `download_osm_india.py` for Delhi/Bangalore/etc.

## Safety notes
- Never hand-edit `net.xml` directly; use `netconvert` patch files or Python XML edits with validation.
- Validate with `sumo -n network.net.xml` before running TraCI.
