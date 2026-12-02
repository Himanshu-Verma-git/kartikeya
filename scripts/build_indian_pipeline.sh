#!/usr/bin/env bash
# End-to-end pipeline for Indian SUMO network:
#   1. Download base network (grid4x4 from LibSignal - German urban grid)
#   2. Remodel for Indian road conditions
#   3. Verify files are functional
#
# Run: bash scripts/build_indian_pipeline.sh
#
# NOTE: Steps requiring SUMO/netconvert (validation with sumo -n) are skipped
# until SUMO is installed on the target EC2. Structural XML verification runs
# without SUMO.

set -euo pipefail

BASE_DIR="sumo/base_network"
INDIA_DIR="sumo/india_network"

echo "============================================================"
echo "  Indian SUMO Network Build Pipeline"
echo "============================================================"
echo ""

echo "--- Step 1: Download base network (grid4x4 from LibSignal) ---"
if [ ! -f "$BASE_DIR/grid4x4.net.xml" ]; then
    python scripts/download_base_network.py
else
    echo "  Base network already exists, skipping download."
fi

echo ""
echo "--- Step 2: Remodel for Indian road conditions ---"
python scripts/indianize_network.py \
    --net "$BASE_DIR/grid4x4.net.xml" \
    --rou "$BASE_DIR/grid4x4.rou.xml" \
    --tll "$BASE_DIR/grid4x4.tll.xml" \
    --out "$INDIA_DIR"

echo ""
echo "--- Step 3: Verify Indian network files ---"
python scripts/verify_indian_net.py \
    --net "$INDIA_DIR/india_network.net.xml" \
    --rou "$INDIA_DIR/india_network.rou.xml" \
    --tll "$INDIA_DIR/india_network.tll.xml" \
    --cfg "$INDIA_DIR/india_network.sumocfg"

echo ""
echo "============================================================"
echo "  Pipeline complete."
echo "  Indian network files in: $INDIA_DIR/"
echo "  Next: Run 'sumo -n $INDIA_DIR/india_network.net.xml' on EC2"
echo "        to validate with SUMO (requires SUMO installation)."
echo "============================================================"
