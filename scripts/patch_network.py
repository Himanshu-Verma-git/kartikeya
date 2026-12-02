"""Post-process the SUMO net.xml and rou.xml to match architecture decisions.

- Allow lane-changing freedom on all edges (vehicles can change lanes to reach
  destination; no hardcoded lane restrictions per vehicle class).
- Tune edge types (arterial vs local): lane counts and speeds for Indian roads.
- Remove any bus-only edges / vClass restrictions.
- Align edge ids with network.yaml where possible (log only; manual map if needed).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import xml.etree.ElementTree as ET
except ImportError:
    ET = None


# Indian-tuned defaults per edge type
TYPE_DEFAULTS = {
    "arterial": {"lanes": "3", "speed": "13.9"},   # ~50 km/h arterial
    "local":    {"lanes": "2", "speed": "11.1"},   # ~40 km/h local
    "residential": {"lanes": "2", "speed": "8.3"}, # ~30 km/h
}


def _parse_net(net_path):
    if ET is None:
        print("xml.etree.ElementTree unavailable")
        sys.exit(1)
    tree = ET.parse(net_path)
    return tree, tree.getroot()


def _write_net(tree, net_path):
    tree.write(net_path, encoding="utf-8", xml_declaration=True)


def patch_net(net_path: str):
    tree, root = _parse_net(net_path)

    # 1. Edge-level: ensure every edge allows all passenger classes & lane change
    for edge in root.findall("edge"):
        eid = edge.get("id", "")
        # Remove any <lane allow="..."> restrictions that hardcode lanes
        for lane in edge.findall("lane"):
            # Set all passenger classes allowed; disallow nothing for cars/2wheeler/auto
            allow = lane.get("allow", "")
            if allow:
                # Keep only permissive classes, drop bus/coach/truck restrictions
                classes = [c for c in allow.split()
                           if c not in ("bus", "coach", "truck", "trailer")]
                lane.set("allow", " ".join(classes) if classes else "passenger")
            # Ensure laneChange not disabled
            lane.set("laneChangeMode", "512")  # permissive strategic + lateral

        # Tune type-based defaults if edge has no explicit numLanes/speed
        edge_type = edge.get("type", "local")
        for lane in edge.findall("lane"):
            if not lane.get("width"):
                lane.set("width", "3.5")  # typical Indian lane width
            if not lane.get("speed"):
                lane.set("speed", TYPE_DEFAULTS.get(edge_type, TYPE_DEFAULTS["local"])["speed"])

    _write_net(tree, net_path)
    print(f"Patched net: {net_path}")


def patch_rou(rou_path: str):
    """Remove any remaining bus vehicle entries from routes."""
    path = Path(rou_path)
    if not path.exists():
        print(f"Route file not found (skipping): {rou_path}")
        return

    text = path.read_text(encoding="utf-8")
    import re
    # Remove bus/coach vTypes
    text = re.sub(r'<vType[^>]*id="[^"]*(?:bus|coach)[^"]*"[^>]*/>\s*',
                  '', text, flags=re.IGNORECASE)
    # Remove vehicle entries using bus/coach types
    lines = [l for l in text.splitlines()
             if not re.search(r'type="[^"]*(?:bus|coach)[^"]*"', l, re.IGNORECASE)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Patched routes: {rou_path}")


def main():
    parser = argparse.ArgumentParser(description="Patch SUMO net/rou for Indian edge-level control")
    parser.add_argument("--net", required=True, help="SUMO net.xml path")
    parser.add_argument("--rou", default=None, help="Optional .rou.xml to de-bus")
    args = parser.parse_args()

    patch_net(args.net)
    if args.rou:
        patch_rou(args.rou)


if __name__ == "__main__":
    main()
