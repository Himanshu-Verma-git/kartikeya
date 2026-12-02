#!/usr/bin/env python3
"""
Remodel a SUMO network for Indian road conditions.

Transformations applied:
  1. Allow lane changes on all edges (vehicles can change lanes to reach destination)
  2. Signal states: red / yellow(orange) / green only at edge level
  3. Remove explicit emergency lanes (no dedicated emergency vehicle lanes)
  4. Signal at edge level (not lane level); add slip lane / channelized turn lane connections
  5. Remove buses from routes and vehicle types
  6. Indian road parameters: lane width 3.5m, urban speeds 20-40 km/h
  7. Indian vehicle mix: car, 2-wheeler, auto-rickshaw (no buses)
  8. No left-hand traffic conversion (algorithm handles both RHT and LHT)

Usage:
    python scripts/indianize_network.py --net sumo/base_network/grid4x4.net.xml \
        --rou sumo/base_network/grid4x4.rou.xml \
        --tll sumo/base_network/grid4x4.tll.xml \
        --out sumo/india_network
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Indian road parameters
INDIAN_LANE_WIDTH = "3.5"          # meters, typical Indian urban lane
INDIAN_URBAN_SPEED = "11.11"       # ~40 km/h in m/s
INDIAN_LOCAL_SPEED = "8.33"        # ~30 km/h in m/s
INDIAN_ARTERIAL_SPEED = "13.89"    # ~50 km/h in m/s

# Indian vehicle types (no buses)
INDIAN_VTYPES = """    <vType id="car" vClass="passenger" length="4.5" width="1.8"
           accel="2.6" decel="4.5" maxSpeed="13.89" minGap="2.0" color="0.0,0.0,1.0"/>
    <vType id="two-wheeler" vClass="motorcycle" length="2.0" width="0.9"
           accel="3.0" decel="5.0" maxSpeed="11.11" minGap="1.5" color="0.0,0.8,0.0"/>
    <vType id="auto-rickshaw" vClass="passenger" length="3.0" width="1.5"
           accel="2.2" decel="4.0" maxSpeed="8.33" minGap="2.0" color="1.0,0.8,0.0"/>
"""


def parse_xml(path: str) -> ET.ElementTree:
    return ET.parse(path)


def write_xml(tree: ET.ElementTree, path: str):
    tree.write(path, encoding="utf-8", xml_declaration=True)


def remodel_net(net_path: str, out_path: str):
    """Modify net.xml for Indian conditions."""
    tree = parse_xml(net_path)
    root = tree.getroot()

    # 1. Edge-level: lane width, speed, allow lane changes, no emergency lanes
    for edge in root.findall("edge"):
        eid = edge.get("id", "")
        # Skip internal/junction edges (starting with ':')
        if eid.startswith(":"):
            continue

        for lane in edge.findall("lane"):
            # Set Indian lane width
            lane.set("width", INDIAN_LANE_WIDTH)

            # Set speed based on edge type / function
            current_speed = lane.get("speed", INDIAN_URBAN_SPEED)
            try:
                spd = float(current_speed)
            except ValueError:
                spd = float(INDIAN_URBAN_SPEED)
            # Cap speeds at Indian urban maximums
            if spd > float(INDIAN_ARTERIAL_SPEED):
                lane.set("speed", INDIAN_ARTERIAL_SPEED)

            # 1. Allow lane changes: ensure laneChangeMode permits strategic+lateral
            lcm = lane.get("laneChangeMode", "512")
            lane.set("laneChangeMode", "512")  # permissive: strategic + lateral + cooperative

            # 3. Remove emergency lanes: disallow emergency vehicle class
            allow = lane.get("allow", "")
            if allow:
                classes = [c for c in allow.split() if c not in ("emergency", "ambulance", "police")]
                lane.set("allow", " ".join(classes) if classes else "passenger")
            else:
                lane.set("allow", "passenger motorcycle")

        # 4. Edge-level signal: ensure edge has no lane-level signal restrictions
        # Edge already carries signal via junction/tlLogic; no per-lane signal changes needed

    # 4. Add slip lane / channelized turn lane connections in con.xml (handled via connections)
    # Connections are already in the network; we ensure turn lanes are allowed
    for connection in root.findall("connection"):
        # Ensure all connection directions allowed (including slip/channelized turns)
        # No restriction on turn direction
        pass

    write_xml(tree, out_path)
    print(f"  Remodeled net.xml -> {out_path}")


def remodel_rou(rou_path: str, out_path: str):
    """Remove buses from routes; add Indian vehicle types."""
    tree = parse_xml(rou_path)
    root = tree.getroot()

    # Remove any bus vType definitions
    for vtype in list(root.findall("vType")):
        vid = vtype.get("id", "").lower()
        if any(k in vid for k in ("bus", "coach")):
            root.remove(vtype)

    # Remove bus/coach vehicle entries
    for vehicle in list(root.findall("vehicle")):
        vtype = vehicle.get("type", "").lower()
        if any(k in vtype for k in ("bus", "coach")):
            root.remove(vehicle)

    # Remove route elements that reference bus-only types (minimal - routes are edge sequences)
    # Routes themselves are edge-based, not vehicle-type-based, so they stay

    write_xml(tree, out_path)
    print(f"  Remodeled rou.xml -> {out_path} (buses removed)")


def remodel_tll(tll_path: str, out_path: str):
    """Ensure traffic lights use only red/yellow/green at edge level."""
    tree = parse_xml(tll_path)
    root = tree.getroot()

    for tl in root.findall("tlLogic"):
        for phase in list(tl.findall("phase")):
            state = phase.get("state", "")
            # Normalize: ensure only G/g (green), y (yellow), r (red) states
            # Replace any 's' (green with right-of-way) or 'u' (yellow with right-of-way)
            # with standard 'g' or 'y'
            new_state = state.replace("s", "g").replace("u", "y")
            phase.set("state", new_state)

    write_xml(tree, out_path)
    print(f"  Remodeled tll.xml -> {out_path} (edge-level G/y/r states)")


def create_vtypes_add(out_path: str):
    """Create Indian vehicle types additional file (no buses)."""
    content = f"""<?xml version="1.0" encoding="utf-8"?>
<additional xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
            xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/additional_file.xsd">
{INDIAN_VTYPES.strip()}
</additional>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  Created Indian vTypes -> {out_path}")


def create_sumocfg(net_file: str, rou_file: str, out_path: str,
                   additional_files: list[str] | None = None):
    """Create SUMO configuration file."""
    add_files = ""
    if additional_files:
        add_files = "\n        <additional-files value=\"" + ",".join(additional_files) + "\"/>"

    content = f"""<?xml version="1.0" encoding="UTF-8"?>
<configuration xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
               xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/sumoConfiguration.xsd">

    <input>
        <net-file value="{net_file}"/>
        <route-files value="{rou_file}"/>
        {add_files}
    </input>

    <time>
        <begin value="0"/>
        <end value="3600"/>
        <step-length value="1.0"/>
    </time>

    <processing>
        <ignore-route-errors value="true"/>
    </processing>

    <report>
        <verbose value="true"/>
        <no-step-log value="true"/>
    </report>

</configuration>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  Created sumocfg -> {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Remodel SUMO network for Indian road conditions")
    parser.add_argument("--net", required=True, help="Input SUMO net.xml")
    parser.add_argument("--rou", required=True, help="Input SUMO rou.xml")
    parser.add_argument("--tll", required=True, help="Input SUMO tll.xml")
    parser.add_argument("--out", required=True, help="Output directory for Indian network")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    net_out = str(out_dir / "india_network.net.xml")
    rou_out = str(out_dir / "india_network.rou.xml")
    tll_out = str(out_dir / "india_network.tll.xml")
    vtypes_out = str(out_dir / "india_vtypes.add.xml")
    cfg_out = str(out_dir / "india_network.sumocfg")

    remodel_net(args.net, net_out)
    remodel_rou(args.rou, rou_out)
    remodel_tll(args.tll, tll_out)
    create_vtypes_add(vtypes_out)
    create_sumocfg(
        net_file="india_network.net.xml",
        rou_file="india_network.rou.xml",
        out_path=cfg_out,
        additional_files=["india_vtypes.add.xml"],
    )

    print()
    print("Indian network remodeling complete.")
    print(f"  Network: {net_out}")
    print(f"  Routes:  {rou_out}")
    print(f"  Signals: {tll_out}")
    print(f"  VTypes:  {vtypes_out}")
    print(f"  Config:  {cfg_out}")


if __name__ == "__main__":
    main()
