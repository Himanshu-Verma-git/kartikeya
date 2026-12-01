#!/usr/bin/env bash
# End-to-end pipeline: OSM -> SUMO net -> trips -> patch -> validate
# Run: bash scripts/build_india_pipeline.sh [city_key]

set -euo pipefail

CITY="${1:-mumbai_kg}"
OSM="sumo/${CITY}.osm"
NET="sumo/india_network.net.xml"
ROU="sumo/india_trips.rou.xml"
CFG="sumo/india_network.sumocfg"

echo "=== Step 1: Download OSM for $CITY ==="
python scripts/download_osm_india.py --city "$CITY" --out "$OSM"

echo "=== Step 2: Build SUMO network (netconvert) ==="
bash scripts/build_india_net.sh "$OSM" "$NET"

echo "=== Step 3: Generate trips (no buses) ==="
python scripts/generate_trips.py -n "$NET" -r "$ROU" -e 3600

echo "=== Step 4: Patch network (lane freedom, no buses, Indian types) ==="
python scripts/patch_network.py --net "$NET" --rou "$ROU"

echo "=== Step 5: Validate network loads in SUMO ==="
sumo -n "$NET" || echo "SUMO validation failed (check netconvert_errors.log)"

echo "=== Pipeline complete ==="
echo "Network: $NET"
echo "Routes:  $ROU"
echo "Config:  $CFG"
