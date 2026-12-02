#!/usr/bin/env bash
# Build a SUMO network from an OSM extract, tuned for Indian urban roads.
# Run: bash scripts/build_india_net.sh

set -euo pipefail

OSM_FILE="${1:-sumo/mumbai.osm}"
NET_FILE="${2:-sumo/india_network.net.xml}"

SUMO_BIN="${SUMO_HOME:-/usr/share/sumo}/bin/netconvert"

if [ ! -f "$OSM_FILE" ]; then
  echo "OSM file not found: $OSM_FILE"
  echo "Run: python scripts/download_osm_india.py --city mumbai_kg --out sumo/mumbai.osm"
  exit 1
fi

echo "Converting OSM -> SUMO network: $OSM_FILE -> $NET_FILE"

"$SUMO_BIN" \
  --osm-files "$OSM_FILE" \
  --output-file "$NET_FILE" \
  --output.street-names \
  --output.original-names \
  --geometry.remove \
  --roundabouts.guess \
  --ramps.guess \
  --junctions.join \
  --junctions.join-dist 5.0 \
  --tls.guess-signals \
  --tls.discard-simple \
  --tls.join \
  --try-join-tls \
  --no-turnarounds \
  --crossings.guess \
  --osm.lane-access \
  --osm.all-attributes \
  --osm.extra-attributes all \
  --ignore-errors \
  --error-log sumo/netconvert_errors.log

echo "Done: $NET_FILE"
echo "Validate with: sumo -n $NET_FILE"
