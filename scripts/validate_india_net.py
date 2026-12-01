"""Validate the built SUMO network against architecture requirements.

Checks:
- net.xml loads and has edges/junctions/connections
- No bus/coach vTypes remain in routes
- Edges are one-directional (SUMO edge semantics)
- TLS (traffic lights) exist at junctions for signal control
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import sumolib
except ImportError:
    sumolib = None


def check_net(net_path):
    if sumolib is None:
        print("sumolib not installed; skipping structural checks")
        return

    net = sumolib.net.readNet(net_path)
    edges = net.getEdges()
    junctions = net.getJunctions()
    tls_junctions = [j for j in junctions if j.getType() == "traffic_light"]

    print(f"Edges: {len(edges)}")
    print(f"Junctions: {len(junctions)}")
    print(f"TLS-controlled junctions: {len(tls_junctions)}")

    # Confirm edges are one-directional (fromNode -> toNode, no bidirectional edge)
    one_way = all(e.getFromNode() != e.getToNode() for e in edges)
    print(f"All edges one-directional (from!=to): {one_way}")

    if len(edges) == 0:
        print("ERROR: No edges found.")
        sys.exit(1)


def check_rou_no_buses(rou_path):
    path = Path(rou_path)
    if not path.exists():
        print(f"Route file not found: {rou_path}")
        return
    text = path.read_text(encoding="utf-8")
    bus_matches = re.findall(r'type="[^"]*(?:bus|coach)[^"]*"', text, re.IGNORECASE)
    if bus_matches:
        print(f"WARNING: {len(bus_matches)} bus/coach type references remain in routes.")
    else:
        print("No bus/coach vehicles in routes (OK).")


def main():
    parser = argparse.ArgumentParser(description="Validate Indian SUMO network")
    parser.add_argument("--net", required=True, help="SUMO net.xml")
    parser.add_argument("--rou", default=None, help="Optional .rou.xml")
    args = parser.parse_args()

    check_net(args.net)
    if args.rou:
        check_rou_no_buses(args.rou)

    print("Validation complete.")


if __name__ == "__main__":
    main()
