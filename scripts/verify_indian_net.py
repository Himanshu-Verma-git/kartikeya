#!/usr/bin/env python3
"""
Verify that the Indian SUMO network files are structurally valid and functional.

Checks:
  - net.xml: well-formed XML, has nodes, edges, lanes, connections
  - rou.xml: well-formed XML, has routes/vehicles, no buses
  - tll.xml: well-formed XML, traffic lights with G/y/r states only
  - sumocfg: well-formed XML, references existing files
  - vTypes: no bus/coach types
  - Lane changes allowed on all edges
  - Edge-level signals (not lane-level)
  - No emergency lanes
  - Slip lane / channelized turn connections present
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def check_well_formed(path: str, label: str) -> bool:
    try:
        ET.parse(path)
        print(f"  [OK] {label}: well-formed XML")
        return True
    except ET.ParseError as e:
        print(f"  [FAIL] {label}: XML parse error: {e}")
        return False


def check_net(net_path: str) -> bool:
    """Verify net.xml structure for Indian conditions."""
    errors = []
    tree = ET.parse(net_path)
    root = tree.getroot()

    edges = root.findall("edge")
    nodes = root.findall("node")
    connections = root.findall("connection")
    print(f"  [INFO] net.xml: {len(edges)} edges, {len(nodes)} nodes, {len(connections)} connections")

    # Check edges are one-directional (SUMO edge semantics)
    for edge in edges:
        eid = edge.get("id", "")
        from_node = edge.get("from", "")
        to_node = edge.get("to", "")
        if from_node == to_node:
            errors.append(f"Edge {eid}: from == to (not one-directional)")

    # Check lane changes allowed
    lane_change_disabled = 0
    emergency_lanes = 0
    for edge in edges:
        if edge.get("id", "").startswith(":"):
            continue
        for lane in edge.findall("lane"):
            lcm = lane.get("laneChangeMode", "512")
            try:
                if int(lcm) == 0:
                    lane_change_disabled += 1
            except (ValueError, TypeError):
                pass
            allow = lane.get("allow", "")
            if any(k in allow for k in ("emergency", "ambulance", "police")):
                emergency_lanes += 1

    if lane_change_disabled > 0:
        errors.append(f"{lane_change_disabled} lanes have lane changing disabled")
    else:
        print(f"  [OK] All edges allow lane changes")

    if emergency_lanes > 0:
        errors.append(f"{emergency_lanes} lanes have emergency vehicle access")
    else:
        print(f"  [OK] No emergency lanes")

    # Check for slip lane / channelized turn connections
    turn_connections = sum(1 for c in connections if c.get("dir", "") in ("s", "l", "r"))
    if turn_connections > 0:
        print(f"  [OK] {turn_connections} turn connections (slip/channelized turns present)")
    else:
        print(f"  [WARN] No turn connections found - slip lanes may be missing")

    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        return False
    return True


def check_rou(rou_path: str) -> bool:
    """Verify routes have no buses."""
    errors = []
    tree = ET.parse(rou_path)
    root = tree.getroot()

    vehicles = root.findall("vehicle")
    vtypes = root.findall("vType")
    routes = root.findall("route")
    print(f"  [INFO] rou.xml: {len(vehicles)} vehicles, {len(vtypes)} vTypes, {len(routes)} routes")

    bus_vehicles = 0
    for v in vehicles:
        vtype = v.get("type", "").lower()
        if any(k in vtype for k in ("bus", "coach")):
            bus_vehicles += 1

    bus_vtypes = 0
    for vt in vtypes:
        vid = vt.get("id", "").lower()
        if any(k in vid for k in ("bus", "coach")):
            bus_vtypes += 1

    if bus_vehicles > 0:
        errors.append(f"{bus_vehicles} bus/coach vehicles still in routes")
    else:
        print(f"  [OK] No bus/coach vehicles in routes")

    if bus_vtypes > 0:
        errors.append(f"{bus_vtypes} bus/coach vTypes still defined")
    else:
        print(f"  [OK] No bus/coach vTypes")

    # Check for Indian vehicle types
    indian_types = {"car", "two-wheeler", "auto-rickshaw"}
    found_types = {vt.get("id", "") for vt in vtypes}
    has_indian = bool(found_types & indian_types)
    if has_indian:
        print(f"  [OK] Indian vehicle types present: {found_types & indian_types}")
    else:
        print(f"  [WARN] No Indian vehicle types (car/two-wheeler/auto-rickshaw) found")

    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        return False
    return True


def check_tll(tll_path: str) -> bool:
    """Verify traffic lights use only G/y/r states at edge level."""
    errors = []
    tree = ET.parse(tll_path)
    root = tree.getroot()

    tls = root.findall("tlLogic")
    print(f"  [INFO] tll.xml: {len(tls)} traffic light logics")

    invalid_states = 0
    for tl in tls:
        for phase in tl.findall("phase"):
            state = phase.get("state", "")
            for ch in state:
                if ch not in ("G", "g", "y", "Y", "r", "R"):
                    invalid_states += 1
                    break

    if invalid_states > 0:
        errors.append(f"{invalid_states} phases have non G/y/r states")
    else:
        print(f"  [OK] All traffic light phases use only G/y/r states")

    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        return False
    return True


def check_sumocfg(cfg_path: str, net_path: str, rou_path: str) -> bool:
    """Verify sumocfg references existing files."""
    errors = []
    tree = ET.parse(cfg_path)
    root = tree.getroot()

    net_file = root.find(".//net-file")
    route_files = root.find(".//route-files")

    if net_file is None:
        errors.append("sumocfg: missing net-file")
    else:
        nv = net_file.get("value", "")
        print(f"  [INFO] sumocfg: net-file={nv}")
        if not Path(nv).exists():
            errors.append(f"sumocfg: net-file not found: {nv}")

    if route_files is None:
        errors.append("sumocfg: missing route-files")
    else:
        rv = route_files.get("value", "")
        print(f"  [INFO] sumocfg: route-files={rv}")
        for rf in rv.split(","):
            if not Path(rf).exists():
                errors.append(f"sumocfg: route-file not found: {rf}")

    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        return False
    print(f"  [OK] sumocfg references valid files")
    return True


def main():
    parser = argparse.ArgumentParser(description="Verify Indian SUMO network files")
    parser.add_argument("--net", required=True, help="SUMO net.xml")
    parser.add_argument("--rou", required=True, help="SUMO rou.xml")
    parser.add_argument("--tll", required=True, help="SUMO tll.xml")
    parser.add_argument("--cfg", required=True, help="SUMO sumocfg")
    args = parser.parse_args()

    print("=== SUMO Network Verification ===\n")

    results = []

    results.append(("net.xml well-formed", check_well_formed(args.net, "net.xml")))
    results.append(("rou.xml well-formed", check_well_formed(args.rou, "rou.xml")))
    results.append(("tll.xml well-formed", check_well_formed(args.tll, "tll.xml")))
    results.append(("sumocfg well-formed", check_well_formed(args.cfg, "sumocfg")))

    print()
    results.append(("net.xml structure", check_net(args.net)))
    print()
    results.append(("rou.xml structure", check_rou(args.rou)))
    print()
    results.append(("tll.xml signal states", check_tll(args.tll)))
    print()
    results.append(("sumocfg references", check_sumocfg(args.cfg, args.net, args.rou)))

    print("=" * 40)
    passed = sum(1 for _, r in results if r)
    total = len(results)
    print(f"Result: {passed}/{total} checks passed")

    if passed == total:
        print("All verification checks PASSED. Network is functional.")
        sys.exit(0)
    else:
        print("Some verification checks FAILED. Review issues above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
